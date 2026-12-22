import os
import re
import json
import time
import base64
import hashlib
import argparse
import importlib
import requests

from datetime import datetime
from pathlib import Path
from html.parser import HTMLParser

login = importlib.import_module("01_secure_login")
credentials = importlib.import_module("05c_credential_provider")

BASE = login.BASE_URL
CERT = login.CERT_PATH
ROOT = Path.home() / "FirewallDR_Agent"
BACKUP_DIR = ROOT / "backups"
LOG_DIR = ROOT / "logs"

TIMEOUT = (5, 60)
MAX_BYTES = 50 * 1024 * 1024


class BackupFormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)

        if tag in ("input", "button"):
            name = a.get("name")

            if name:
                default = (
                    "on" if a.get("type") == "checkbox"
                    else ""
                )
                self.fields[name] = a.get("value", default)


def encrypted_format_check(data):
    if not data:
        return False

    if b"<pfsense>" in data.lower():
        return False

    if b"<?xml" in data.lower():
        return False

    if b"<html" in data.lower():
        return False

    # OpenSSL salted Base64 format marker
    match = re.search(
        rb"U2FsdGVkX1[A-Za-z0-9+/=\r\n]+",
        data
    )

    if not match:
        return False

    try:
        encoded = re.sub(rb"\s+", b"", match.group())
        decoded = base64.b64decode(
            encoded, validate=True
        )
        return (
            decoded.startswith(b"Salted__")
            and len(decoded) > 16
        )
    except ValueError:
        return False


def secure_write(path, data):
    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def main():
    os.umask(0o077)

    BACKUP_DIR.mkdir(exist_ok=True, mode=0o700)
    LOG_DIR.mkdir(exist_ok=True, mode=0o700)

    print("=== FIREWALLDR ENCRYPTED BACKUP ===")

    parser = argparse.ArgumentParser(
        description="FirewallDR encrypted backup agent"
    )

    parser.add_argument(
        "--automated",
        action="store_true",
        help="Use systemd encrypted credentials"
    )

    args = parser.parse_args()

    account_password, backup_password, backup_mode = (
        credentials.get_credentials(
            automated=args.automated
        )
    )

    print("Backup Mode:", backup_mode)

    start = time.perf_counter()

    with requests.Session() as s:
        s.trust_env = False
        s.verify = str(CERT)

        print("[1] Connecting securely...", flush=True)

        page = s.get(
            BASE + "/",
            timeout=TIMEOUT,
            allow_redirects=False
        )

        parser = login.LoginParser()
        parser.feed(page.text)

        if (
            page.status_code != 200
            or not parser.csrf
            or "passwordfld" not in page.text
        ):
            raise RuntimeError("Login form unavailable")

        print("[2] Authenticating...", flush=True)

        result = s.post(
            BASE + "/",
            data={
                "__csrf_magic": parser.csrf,
                "usernamefld": login.USERNAME,
                "passwordfld": account_password,
                "login": parser.login_value
            },
            headers={
                "Referer": BASE + "/",
                "Origin": BASE
            },
            timeout=TIMEOUT,
            allow_redirects=False
        )

        if result.status_code != 302:
            raise RuntimeError("Authentication failed")

        print("[3] Reading backup form...", flush=True)

        page = s.get(
            BASE + "/diag_backup.php",
            timeout=TIMEOUT,
            allow_redirects=False
        )

        if (
            page.status_code != 200
            or "passwordfld" in page.text.lower()
            or "backuparea" not in page.text
        ):
            raise RuntimeError("Backup page unavailable")

        form = BackupFormParser()
        form.feed(page.text)

        required = [
            "__csrf_magic",
            "donotbackuprrd",
            "backupdata",
            "backupssh",
            "encrypt",
            "encrypt_password",
            "encrypt_password_confirm",
            "download"
        ]

        if not all(k in form.fields for k in required):
            raise RuntimeError("Backup form has changed")

        if not form.fields["__csrf_magic"]:
            raise RuntimeError("Missing CSRF token")

        payload = {
            "__csrf_magic": form.fields["__csrf_magic"],
            "backuparea": "",
            "donotbackuprrd": form.fields["donotbackuprrd"],
            "backupdata": form.fields["backupdata"],
            "backupssh": form.fields["backupssh"],
            "encrypt": form.fields["encrypt"],
            "encrypt_password": backup_password,
            "encrypt_password_confirm": backup_password,
            "download": form.fields["download"]
        }

        print("[4] Requesting encrypted backup...", flush=True)

        with s.post(
            BASE + "/diag_backup.php",
            data=payload,
            headers={
                "Referer": BASE + "/diag_backup.php",
                "Origin": BASE
            },
            timeout=TIMEOUT,
            allow_redirects=False,
            stream=True
        ) as response:

            print("Backup HTTP Status:", response.status_code)

            if response.status_code != 200:
                raise RuntimeError("Backup request failed")

            disposition = response.headers.get(
                "Content-Disposition", ""
            )

            if "attachment" not in disposition.lower():
                raise RuntimeError("No backup attachment")

            buffer = bytearray()

            for chunk in response.iter_content(65536):
                buffer.extend(chunk)

                if len(buffer) > MAX_BYTES:
                    raise RuntimeError("Backup too large")

            data = bytes(buffer)

    print("[5] Checking encrypted format...", flush=True)

    if not encrypted_format_check(data):
        raise RuntimeError(
            "Encrypted format not verified; nothing saved"
        )

    digest = hashlib.sha256(data).hexdigest()

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    filename = f"config-firewalldr-{timestamp}.xml"
    destination = BACKUP_DIR / filename

    print("[6] Saving encrypted backup...", flush=True)

    secure_write(destination, data)

    stored_digest = hashlib.sha256(
        destination.read_bytes()
    ).hexdigest()

    if stored_digest != digest:
        raise RuntimeError("Stored file hash mismatch")

    elapsed = round(time.perf_counter() - start, 3)

    report = {
        "status": "PASSED",
        "backup_type": backup_mode,
        "timestamp": datetime.now().astimezone().isoformat(),
        "filename": filename,
        "size_bytes": len(data),
        "sha256": digest,
        "tls_verified": True,
        "encrypted_format_verified": True,
        "integrity_verified": True,
        "restore_tested": False,
        "duration_seconds": elapsed
    }

    log_path = LOG_DIR / f"backup_{timestamp}.json"

    secure_write(
        log_path,
        json.dumps(report, indent=2).encode("utf-8")
    )

    print("\n=== BACKUP RESULTS ===")
    print("File:", destination)
    print("Size:", len(data), "bytes")
    print("SHA256:", digest)
    print("Encrypted Format: PASSED")
    print("Storage Integrity: PASSED")
    print("Duration:", elapsed, "seconds")
    print("Log:", log_path)
    print("ENCRYPTED BACKUP: PASSED")


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, RuntimeError, OSError) as e:
        print("ENCRYPTED BACKUP: FAILED")
        print("Error:", e)
        raise SystemExit(1)
