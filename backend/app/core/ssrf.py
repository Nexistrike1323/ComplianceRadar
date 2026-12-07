from __future__ import annotations

import ipaddress
import socket
import time
from dataclasses import dataclass
from typing import Dict, Optional
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import get_settings

_LAST_HOST_REQUEST: Dict[str, float] = {}


class SSRFError(ValueError):
    """Raised when a URL fails SSRF or safety validation."""


def _is_blocked_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_url(url: str, resolve_dns: bool = True) -> str:
    if not url or not isinstance(url, str):
        raise SSRFError("URL must be a non-empty string.")
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise SSRFError(f"Blocked URL scheme '{parsed.scheme}'. Only http/https allowed.")
    if not parsed.hostname:
        raise SSRFError("URL must contain a valid hostname.")
    if parsed.username or parsed.password:
        raise SSRFError("URLs with embedded credentials are not permitted.")

    hostname = parsed.hostname.lower()
    if hostname in ("localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"):
        raise SSRFError(f"Blocked internal hostname '{hostname}'.")

    # Check if hostname is already an IP literal
    ip_lit = None
    try:
        ip_lit = ipaddress.ip_address(hostname)
    except ValueError:
        ip_lit = None
    if ip_lit is not None and _is_blocked_ip(ip_lit):
        raise SSRFError(f"Blocked non-public IP address '{hostname}'.")

    if resolve_dns:
        try:
            addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror as exc:
            raise SSRFError(f"DNS resolution failed for '{hostname}': {exc}") from exc
        for family, _, _, _, sockaddr in addr_info:
            ip_str = sockaddr[0]
            try:
                ip_obj = ipaddress.ip_address(ip_str)
            except ValueError:
                continue
            if _is_blocked_ip(ip_obj):
                raise SSRFError(f"Hostname '{hostname}' resolves to blocked IP '{ip_str}'.")

    return url.strip()


@dataclass
class SafeFetchResult:
    url: str
    status_code: int
    content_type: str
    text: str
    truncated: bool = False


def safe_fetch_url(
    url: str,
    *,
    client: Optional[httpx.Client] = None,
    resolve_dns: bool = True,
    max_redirects: int = 3,
) -> SafeFetchResult:
    settings = get_settings()
    current_url = validate_public_url(url, resolve_dns=resolve_dns)

    owns_client = client is None
    http_client = client or httpx.Client(timeout=settings.http_timeout_seconds, follow_redirects=False)
    try:
        for _ in range(max_redirects + 1):
            host = (urlparse(current_url).hostname or "").lower()
            now = time.monotonic()
            last = _LAST_HOST_REQUEST.get(host)
            if last is not None and (now - last) < settings.http_per_host_delay_seconds:
                time.sleep(max(0.0, settings.http_per_host_delay_seconds - (now - last)))
            _LAST_HOST_REQUEST[host] = time.monotonic()

            resp = http_client.get(
                current_url,
                headers={"User-Agent": f"ComplianceRadarBot/{settings.app_version} (+public-gtm-research)"},
            )
            if resp.status_code in (301, 302, 303, 307, 308) and "location" in resp.headers:
                next_url = urljoin(current_url, resp.headers["location"])
                current_url = validate_public_url(next_url, resolve_dns=resolve_dns)
                continue

            raw = resp.content[: settings.http_max_response_bytes + 1]
            truncated = len(raw) > settings.http_max_response_bytes
            if truncated:
                raw = raw[: settings.http_max_response_bytes]
            return SafeFetchResult(
                url=current_url,
                status_code=resp.status_code,
                content_type=resp.headers.get("content-type", ""),
                text=raw.decode("utf-8", errors="replace"),
                truncated=truncated,
            )
        raise SSRFError("Exceeded maximum safe redirect hops.")
    finally:
        if owns_client:
            http_client.close()
