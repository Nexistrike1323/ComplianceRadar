from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import urllib.robotparser
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.core.ssrf import SSRFError, safe_fetch_url
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

_DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")

_SUBPAGE_PATHS = [
    ("/security", "Security & Trust Page", 0.90),
    ("/trust", "Trust Center", 0.90),
    ("/careers", "Careers Page", 0.88),
    ("/jobs", "Jobs Page", 0.88),
    ("/news", "News & Press", 0.82),
    ("/blog", "Company Blog", 0.78),
    ("/about", "About & Leadership", 0.80),
]

_TECH_AND_POSTURE_MARKERS = [
    ("Cloudflare", "cloudflare"),
    ("AWS", "amazonaws.com"),
    ("Okta", "okta.com"),
    ("Next.js / React", "__next"),
    ("HubSpot", "hs-scripts.com"),
    ("Vanta Trust Center", "app.vanta.com"),
    ("Drata Trust Center", "drata.com"),
    ("SafeBase Trust", "safebase.io"),
    ("SOC 2 Mentioned", "soc 2"),
    ("ISO 27001 Mentioned", "iso 27001"),
    ("HIPAA Mentioned", "hipaa"),
    ("FedRAMP Mentioned", "fedramp"),
]

_GREENHOUSE_RE = re.compile(r"https?://(?:boards|job-boards)\.greenhouse\.io/([a-zA-Z0-9_-]+)", re.IGNORECASE)
_LEVER_RE = re.compile(r"https?://jobs\.lever\.co/([a-zA-Z0-9_-]+)", re.IGNORECASE)

_LEADERSHIP_TITLE_RE = re.compile(
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z.'-]+){1,2})\s*(?:[-–—,|•]|\bis\b)\s*"
    r"(Chief Information Security Officer|CISO|Chief Executive Officer|CEO|Chief Technology Officer|CTO|"
    r"VP of Security|VP of Engineering|Head of Security|Director of Security|Head of Compliance)",
)


def normalize_domain(raw: str) -> str:
    if not raw:
        raise ValueError("Domain cannot be empty.")
    val = raw.strip().lower()
    if "://" in val:
        parsed = urlparse(val)
        val = parsed.hostname or ""
    else:
        val = val.split("/")[0].split(":")[0]
    if val.startswith("www."):
        val = val[4:]
    if not _DOMAIN_RE.match(val):
        raise ValueError(f"Invalid domain format: '{raw}'")
    return val


def create_or_get_company(
    store: SQLiteStore,
    *,
    name: str,
    domain: str,
    industry: str = "Unknown",
    geography: str = "Unknown",
    employee_range: str = "Unknown",
    description: str = "",
    source_name: str = "manual",
    source_url: str = "",
    is_demo: bool = False,
) -> Tuple[Dict[str, Any], bool]:
    norm_domain = normalize_domain(domain)
    existing = store.query_one("SELECT * FROM companies WHERE normalized_domain = ?", (norm_domain,))
    if existing:
        return existing, False

    now = utcnow_iso()
    company_id = new_uuid_str()
    provenance = {
        "name": {"source": source_name, "updated_at": now},
        "domain": {"source": source_name, "updated_at": now},
    }
    if industry != "Unknown":
        provenance["industry"] = {"source": source_name, "updated_at": now}
    if geography != "Unknown":
        provenance["geography"] = {"source": source_name, "updated_at": now}

    store.execute(
        """
        INSERT INTO companies
        (id, name, normalized_domain, industry, geography, employee_range, description,
         tech_stack_json, enrichment_status, provenance_json, is_demo, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 'pending', ?, ?, ?, ?)
        """,
        (
            company_id,
            name.strip() or norm_domain,
            norm_domain,
            industry or "Unknown",
            geography or "Unknown",
            employee_range or "Unknown",
            description or "",
            json.dumps(provenance),
            1 if is_demo else 0,
            now,
            now,
        ),
    )
    store.execute(
        """
        INSERT INTO company_domains (id, company_id, domain, is_primary, dns_verified, https_verified, created_at)
        VALUES (?, ?, ?, 1, 0, 0, ?)
        """,
        (new_uuid_str(), company_id, norm_domain, now),
    )
    store.execute(
        """
        INSERT INTO company_sources (id, company_id, source_name, source_url, discovered_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (new_uuid_str(), company_id, source_name, source_url or f"https://{norm_domain}", now),
    )
    created = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    assert created is not None
    return created, True


def import_companies_csv(
    store: SQLiteStore,
    csv_text: str,
    *,
    source_name: str = "csv_import",
    is_demo: bool = False,
) -> Dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    created_count = 0
    duplicate_count = 0
    errors: List[str] = []
    imported_ids: List[str] = []

    for idx, row in enumerate(reader, start=2):
        norm_row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        domain = norm_row.get("domain") or norm_row.get("website") or norm_row.get("url") or ""
        name = norm_row.get("name") or norm_row.get("company") or norm_row.get("company_name") or ""
        if not domain:
            errors.append(f"Row {idx}: missing domain")
            continue
        try:
            company, created = create_or_get_company(
                store,
                name=name or domain,
                domain=domain,
                industry=norm_row.get("industry") or "Unknown",
                geography=norm_row.get("geography") or norm_row.get("country") or "Unknown",
                employee_range=norm_row.get("employee_range") or norm_row.get("size") or "Unknown",
                description=norm_row.get("description") or "",
                source_name=source_name,
                is_demo=is_demo,
            )
            imported_ids.append(company["id"])
            if created:
                created_count += 1
            else:
                duplicate_count += 1
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return {
        "created": created_count,
        "duplicates": duplicate_count,
        "errors": errors,
        "company_ids": imported_ids,
    }


def add_evidence_document(
    store: SQLiteStore,
    *,
    company_id: str,
    source_url: str,
    title: str,
    text: str,
    source_credibility: float = 0.75,
    is_demo: bool = False,
) -> Dict[str, Any]:
    clean_text = re.sub(r"\s+", " ", text or "").strip()
    content_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()
    existing = store.query_one(
        "SELECT * FROM evidence_documents WHERE company_id = ? AND content_hash = ?",
        (company_id, content_hash),
    )
    if existing:
        return existing

    doc_id = new_uuid_str()
    excerpt = clean_text[:600]
    now = utcnow_iso()
    store.execute(
        """
        INSERT INTO evidence_documents
        (id, company_id, source_url, title, content_hash, excerpt, raw_text, source_credibility, is_demo, collected_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (doc_id, company_id, source_url, title[:500], content_hash, excerpt, clean_text[:20000], source_credibility, 1 if is_demo else 0, now),
    )
    row = store.query_one("SELECT * FROM evidence_documents WHERE id = ?", (doc_id,))
    assert row is not None
    return row


def _fetch_robots_parser(
    base_url: str,
    *,
    client: Optional[httpx.Client],
    resolve_dns: bool,
) -> Optional[urllib.robotparser.RobotFileParser]:
    if not get_settings().respect_robots_txt:
        return None
    try:
        res = safe_fetch_url(f"{base_url}/robots.txt", client=client, resolve_dns=resolve_dns)
        if res.status_code == 200 and res.text:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(res.text.splitlines())
            return rp
    except Exception:
        return None
    return None


def _is_allowed_by_robots(rp: Optional[urllib.robotparser.RobotFileParser], url: str) -> bool:
    if rp is None:
        return True
    try:
        return rp.can_fetch("ComplianceRadarBot", url)
    except Exception:
        return True


def _extract_public_contacts(
    store: SQLiteStore,
    company_id: str,
    text: str,
    source_url: str,
    is_demo: bool,
) -> int:
    added = 0
    for match in _LEADERSHIP_TITLE_RE.finditer(text or ""):
        full_name = match.group(1).strip()
        title = match.group(2).strip()
        existing = store.query_one(
            "SELECT id FROM contacts WHERE company_id = ? AND LOWER(full_name) = ?",
            (company_id, full_name.lower()),
        )
        if existing:
            continue
        role = "Executive Sponsor"
        tl = title.lower()
        if "ciso" in tl or "security" in tl:
            role = "Security Decision Maker"
        elif "cto" in tl or "engineering" in tl:
            role = "Technical Buyer"
        elif "ceo" in tl:
            role = "Economic Buyer"
        elif "compliance" in tl:
            role = "Champion"

        cid = new_uuid_str()
        now = utcnow_iso()
        store.execute(
            """
            INSERT INTO contacts
            (id, company_id, full_name, job_title, department, seniority, data_source, verification_status, buying_committee_role, is_demo, created_at)
            VALUES (?, ?, ?, ?, 'Leadership', 'Executive', ?, 'public_professional', ?, ?, ?)
            """,
            (cid, company_id, full_name, title, source_url[:120], role, 1 if is_demo else 0, now),
        )
        store.execute(
            """
            INSERT OR IGNORE INTO buying_committees (id, company_id, contact_id, role_type, confidence, rationale, created_at)
            VALUES (?, ?, ?, ?, 0.72, ?, ?)
            """,
            (new_uuid_str(), company_id, cid, role, f"Extracted from public page {source_url}", now),
        )
        added += 1
    return added


def _crawl_job_boards_from_html(
    store: SQLiteStore,
    company_id: str,
    html_text: str,
    *,
    client: Optional[httpx.Client],
    resolve_dns: bool,
    is_demo: bool,
) -> List[str]:
    evidence_ids: List[str] = []

    # Greenhouse public boards API
    for slug in set(_GREENHOUSE_RE.findall(html_text or "")):
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
        try:
            res = safe_fetch_url(api_url, client=client, resolve_dns=resolve_dns)
            if res.status_code == 200:
                jobs = json.loads(res.text).get("jobs", [])
                sec_jobs = [
                    j for j in jobs
                    if any(k in (j.get("title") or "").lower() for k in ("security", "compliance", "ciso", "soc", "appsec"))
                ]
                if sec_jobs:
                    summary = " | ".join(f"Open role: {j.get('title')} ({j.get('absolute_url', '')})" for j in sec_jobs[:8])
                    doc = add_evidence_document(
                        store,
                        company_id=company_id,
                        source_url=f"https://boards.greenhouse.io/{slug}",
                        title=f"Greenhouse Security Openings ({len(sec_jobs)} roles)",
                        text=f"We are hiring the following security roles: {summary}",
                        source_credibility=0.92,
                        is_demo=is_demo,
                    )
                    evidence_ids.append(doc["id"])
        except Exception:
            pass

    # Lever public postings API
    for slug in set(_LEVER_RE.findall(html_text or "")):
        api_url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
        try:
            res = safe_fetch_url(api_url, client=client, resolve_dns=resolve_dns)
            if res.status_code == 200:
                jobs = json.loads(res.text)
                if isinstance(jobs, list):
                    sec_jobs = [
                        j for j in jobs
                        if any(k in (j.get("text") or "").lower() for k in ("security", "compliance", "ciso", "soc", "appsec"))
                    ]
                    if sec_jobs:
                        summary = " | ".join(f"Open role: {j.get('text')} ({j.get('hostedUrl', '')})" for j in sec_jobs[:8])
                        doc = add_evidence_document(
                            store,
                            company_id=company_id,
                            source_url=f"https://jobs.lever.co/{slug}",
                            title=f"Lever Security Openings ({len(sec_jobs)} roles)",
                            text=f"We are hiring the following security roles: {summary}",
                            source_credibility=0.92,
                            is_demo=is_demo,
                        )
                        evidence_ids.append(doc["id"])
        except Exception:
            pass

    return evidence_ids


def fetch_sec_edgar_filings(
    store: SQLiteStore,
    company_id: str,
    company_name: str,
    *,
    client: Optional[httpx.Client] = None,
    resolve_dns: bool = True,
    is_demo: bool = False,
) -> List[str]:
    """Queries public SEC EDGAR company_tickers.json & submissions API for US public companies."""
    evidence_ids: List[str] = []
    try:
        res = safe_fetch_url("https://www.sec.gov/files/company_tickers.json", client=client, resolve_dns=resolve_dns)
        if res.status_code != 200:
            return []
        tickers = json.loads(res.text)
        target = company_name.strip().lower().split()[0]
        if len(target) < 3:
            return []
        matched_cik: Optional[str] = None
        for entry in tickers.values():
            title = str(entry.get("title") or "").lower()
            if target in title:
                matched_cik = str(entry["cik_str"]).zfill(10)
                break
        if not matched_cik:
            return []

        sub_url = f"https://data.sec.gov/submissions/CIK{matched_cik}.json"
        sub_res = safe_fetch_url(sub_url, client=client, resolve_dns=resolve_dns)
        if sub_res.status_code != 200:
            return []
        sub_data = json.loads(sub_res.text)
        recent = sub_data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        dates = recent.get("filingDate", [])
        items = recent.get("items", [])
        lines = []
        for idx, form in enumerate(forms[:20]):
            if form in ("8-K", "10-K", "10-Q"):
                f_date = dates[idx] if idx < len(dates) else ""
                f_items = items[idx] if idx < len(items) else ""
                tag = " (Cybersecurity Incident Item 1.05)" if "1.05" in str(f_items) else ""
                lines.append(f"SEC {form} filed {f_date} items={f_items}{tag}")
        if lines:
            doc = add_evidence_document(
                store,
                company_id=company_id,
                source_url=f"https://www.sec.gov/edgar/browse/?CIK={matched_cik}",
                title=f"SEC EDGAR Filings (CIK {matched_cik})",
                text=" ; ".join(lines[:10]),
                source_credibility=0.95,
                is_demo=is_demo,
            )
            evidence_ids.append(doc["id"])
    except Exception:
        return []
    return evidence_ids


def enrich_company_from_public_web(
    store: SQLiteStore,
    company_id: str,
    *,
    client: Optional[httpx.Client] = None,
    resolve_dns: bool = True,
    deep_crawl: bool = True,
    include_sec_edgar: bool = False,
) -> Dict[str, Any]:
    """
    SSRF-protected multi-source public enrichment:
    1. Fetches root homepage + verifies DNS/HTTPS
    2. Checks robots.txt and crawls public subpages (/security, /trust, /careers, /jobs, /news, /blog, /about)
    3. Discovers and queries linked Greenhouse / Lever public job boards
    4. Optionally queries SEC EDGAR public filings
    5. Fingerprints tech stack & compliance posture, extracts public leadership contacts,
       and triggers signal detection + scoring for all new evidence.
    """
    from app.services.scoring_engine import score_company
    from app.services.signal_engine import detect_and_store_signals_for_evidence

    company = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not company:
        raise ValueError(f"Company '{company_id}' not found.")

    domain = company["normalized_domain"]
    base_url = f"https://{domain}"
    now = utcnow_iso()
    is_demo = bool(company.get("is_demo"))

    try:
        res = safe_fetch_url(base_url, client=client, resolve_dns=resolve_dns)
    except (SSRFError, httpx.HTTPError) as exc:
        store.execute(
            "UPDATE companies SET enrichment_status = 'failed', updated_at = ? WHERE id = ?",
            (now, company_id),
        )
        store.add_system_log("WARNING", "discovery.enrichment", f"Enrichment fetch failed for {domain}: {exc}")
        return {"status": "failed", "error": str(exc)}

    soup = BeautifulSoup(res.text, "html.parser")
    page_title = (soup.title.string or "").strip() if soup.title and soup.title.string else domain
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    if meta_tag and meta_tag.get("content"):
        meta_desc = str(meta_tag["content"]).strip()

    combined_html = res.text
    body_text = soup.get_text(separator=" ", strip=True)
    root_doc = add_evidence_document(
        store,
        company_id=company_id,
        source_url=res.url,
        title=page_title,
        text=body_text or meta_desc or page_title,
        source_credibility=0.80,
        is_demo=is_demo,
    )
    collected_evidence_ids = [root_doc["id"]]
    pages_crawled = 1
    contacts_extracted = _extract_public_contacts(store, company_id, body_text, res.url, is_demo)

    # Crawl subpages if deep_crawl is enabled
    if deep_crawl:
        rp = _fetch_robots_parser(base_url, client=client, resolve_dns=resolve_dns)
        for path, label, cred in _SUBPAGE_PATHS:
            sub_url = urljoin(base_url, path)
            if not _is_allowed_by_robots(rp, sub_url):
                continue
            try:
                sub_res = safe_fetch_url(sub_url, client=client, resolve_dns=resolve_dns)
                if sub_res.status_code == 200 and sub_res.text:
                    pages_crawled += 1
                    combined_html += "\n" + sub_res.text
                    sub_soup = BeautifulSoup(sub_res.text, "html.parser")
                    sub_title = (sub_soup.title.string or "").strip() if sub_soup.title and sub_soup.title.string else label
                    sub_text = sub_soup.get_text(separator=" ", strip=True)
                    if len(sub_text) >= 25:
                        sub_doc = add_evidence_document(
                            store,
                            company_id=company_id,
                            source_url=sub_res.url,
                            title=sub_title,
                            text=sub_text,
                            source_credibility=cred,
                            is_demo=is_demo,
                        )
                        collected_evidence_ids.append(sub_doc["id"])
                        contacts_extracted += _extract_public_contacts(store, company_id, sub_text, sub_res.url, is_demo)
            except Exception:
                continue

        # Job boards (Greenhouse / Lever) discovered from HTML links
        collected_evidence_ids.extend(
            _crawl_job_boards_from_html(store, company_id, combined_html, client=client, resolve_dns=resolve_dns, is_demo=is_demo)
        )

    if include_sec_edgar:
        collected_evidence_ids.extend(
            fetch_sec_edgar_filings(store, company_id, company["name"], client=client, resolve_dns=resolve_dns, is_demo=is_demo)
        )

    # Tech stack & security posture fingerprinting across all crawled HTML
    lower_html = combined_html.lower()
    tech_hints: List[str] = []
    for tech, marker in _TECH_AND_POSTURE_MARKERS:
        if marker in lower_html and tech not in tech_hints:
            tech_hints.append(tech)

    provenance = json.loads(company.get("provenance_json") or "{}")
    if meta_desc:
        provenance["description"] = {"source": res.url, "updated_at": now}
    if tech_hints:
        provenance["tech_stack"] = {"source": res.url, "updated_at": now}

    store.execute(
        """
        UPDATE companies
        SET description = CASE WHEN description = '' THEN ? ELSE description END,
            tech_stack_json = ?,
            enrichment_status = 'enriched',
            provenance_json = ?,
            last_enriched_at = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (meta_desc[:1000], json.dumps(tech_hints), json.dumps(provenance), now, now, company_id),
    )
    store.execute(
        "UPDATE company_domains SET dns_verified = 1, https_verified = ? WHERE company_id = ? AND domain = ?",
        (1 if res.url.startswith("https://") else 0, company_id, domain),
    )

    # Run signal detection across all collected evidence & recalculate score
    signals_detected = 0
    for ev_id in collected_evidence_ids:
        sigs = detect_and_store_signals_for_evidence(store, company_id=company_id, evidence_id=ev_id)
        signals_detected += len([s for s in sigs if s["verification_status"] == "TRUE"])
    score_company(store, company_id)

    return {
        "status": "enriched",
        "url": res.url,
        "evidence_id": root_doc["id"],
        "evidence_count": len(collected_evidence_ids),
        "pages_crawled": pages_crawled,
        "contacts_extracted": contacts_extracted,
        "signals_detected": signals_detected,
        "tech_hints": tech_hints,
    }
