import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    has_permission,
    hash_password,
    mask_secret,
    redact_secrets,
    verify_password,
)
from app.core.ssrf import SSRFError, validate_public_url


class TestSecurityAndSSRF(unittest.TestCase):
    def test_password_hashing(self):
        h = hash_password("StrongPass123!")
        self.assertTrue(verify_password("StrongPass123!", h))
        self.assertFalse(verify_password("WrongPass!", h))

    def test_jwt_tokens(self):
        tok = create_access_token("u1", "admin@example.com", "Administrator", expires_minutes=10)
        payload = decode_access_token(tok)
        self.assertEqual(payload["sub"], "u1")
        self.assertEqual(payload["role"], "Administrator")

        expired = create_access_token("u1", "admin@example.com", "Administrator", expires_minutes=-1)
        with self.assertRaises(ValueError):
            decode_access_token(expired)

    def test_encryption_and_redaction(self):
        secret = "pat-na1-supersecret-token-123456"
        enc = encrypt_secret(secret)
        self.assertNotEqual(enc, secret)
        self.assertEqual(decrypt_secret(enc), secret)
        self.assertTrue(mask_secret(secret).startswith("pat-"))
        self.assertIn("REDACTED", redact_secrets(f"Authorization: Bearer {secret}"))

    def test_rbac(self):
        self.assertTrue(has_permission("Administrator", "users:write"))
        self.assertFalse(has_permission("Read-only User", "users:write"))
        self.assertFalse(has_permission("Sales User", "backup:execute"))

    def test_ssrf_blocks_private_and_local_targets(self):
        for bad_url in [
            "http://127.0.0.1:8000/admin",
            "http://localhost/secret",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/internal",
            "file:///etc/passwd",
            "https://user:pass@example.com/",
        ]:
            with self.assertRaises(SSRFError):
                validate_public_url(bad_url, resolve_dns=False)

        self.assertEqual(validate_public_url("https://example.com/security", resolve_dns=False), "https://example.com/security")


if __name__ == "__main__":
    unittest.main()
