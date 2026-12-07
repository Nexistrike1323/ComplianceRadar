# Security Architecture

- **Authentication**: PBKDF2-HMAC-SHA256 (260,000 iterations, random 16-byte salt) + signed HS256 JWT tokens.
- **RBAC**: `Administrator`, `Manager`, `Sales User`, `Read-only User` enforced on every API route.
- **Secret Encryption**: Fernet symmetric encryption at rest; secrets are masked in the UI and redacted from logs and diagnostic reports.
- **SSRF Protection**: `backend/app/core/ssrf.py` blocks loopback, private RFC1918, link-local (`169.254.169.254`), and non-HTTP schemes, and validates redirect hops.
- **Restricted Management Service**: `desktop/management_service.py` binds strictly to `127.0.0.1` and exposes no arbitrary shell execution.
