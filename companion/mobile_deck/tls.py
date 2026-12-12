"""Optional self-signed TLS certificate generation and SHA-256 fingerprint pinning."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from .config import get_app_data_dir


def ensure_self_signed_cert(lan_ip: str, cert_dir: Path | None = None) -> tuple[Path, Path, str]:
    """Ensure cert.pem + key.pem exist and return (cert_path, key_path, sha256_fingerprint)."""
    target_dir = cert_dir or (get_app_data_dir() / "tls")
    target_dir.mkdir(parents=True, exist_ok=True)
    cert_path = target_dir / "cert.pem"
    key_path = target_dir / "key.pem"

    if not cert_path.exists() or not key_path.exists():
        _generate_cert(lan_ip, cert_path, key_path)

    fingerprint = compute_cert_fingerprint(cert_path)
    return cert_path, key_path, fingerprint


def compute_cert_fingerprint(cert_path: Path) -> str:
    """Compute SHA-256 hex digest of the PEM certificate body."""
    raw = cert_path.read_text(encoding="utf-8")
    lines = [line.strip() for line in raw.splitlines() if not line.startswith("-----")]
    import base64

    der = base64.b64decode("".join(lines))
    return hashlib.sha256(der).hexdigest()


def _generate_cert(lan_ip: str, cert_path: Path, key_path: Path) -> None:
    openssl = shutil.which("openssl")
    if openssl:
        subprocess.run(
            [
                openssl,
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-keyout",
                str(key_path),
                "-out",
                str(cert_path),
                "-days",
                "825",
                "-nodes",
                "-subj",
                "/CN=MobileDeck Companion",
                "-addext",
                f"subjectAltName=IP:{lan_ip},IP:127.0.0.1,DNS:localhost",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        return

    raise RuntimeError("OpenSSL binary not found; cannot generate self-signed TLS certificate.")
