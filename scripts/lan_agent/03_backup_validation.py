import os
import re
import json
import stat
import time
import base64
import hashlib

from pathlib import Path
from datetime import datetime

ROOT = Path.home() / "FirewallDR_Agent"
BACKUP_DIR = ROOT / "backups"
LOG_DIR = ROOT / "logs"


def verify_encryption(data):
    lower = data.lower()

    if any(x in lower for x in (
        b"<pfsense>", b"<?xml", b"<html"
    )):
        return False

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


def validate_backup(path):
    start = time.perf_counter()

    timestamp = path.stem.removeprefix(
        "config-firewalldr-"
    )

    log_path = LOG_DIR / f"backup_{timestamp}.json"

    result = {
        "filename": path.name,
        "checks": {},
        "status": "FAILED"
    }

    checks = result["checks"]

    try:
        checks["regular_file"] = (
            path.is_file() and not path.is_symlink()
        )

        checks["metadata_exists"] = (
            log_path.is_file()
            and not log_path.is_symlink()
        )

        if not all(checks.values()):
            raise RuntimeError("Missing or invalid file")

        metadata = json.loads(
            log_path.read_text(encoding="utf-8")
        )

        data = path.read_bytes()
        info = path.stat()

        digest = hashlib.sha256(data).hexdigest()

        checks["filename_match"] = (
            path.name == metadata["filename"]
        )

        checks["size_match"] = (
            len(data) == metadata["size_bytes"]
        )

        checks["sha256_match"] = (
            digest == metadata["sha256"]
        )

        checks["permissions_600"] = (
            stat.S_IMODE(info.st_mode) == 0o600
        )

        checks["owner_match"] = (
            info.st_uid == os.getuid()
        )

        checks["encrypted_format"] = (
            verify_encryption(data)
        )

        checks["original_backup_passed"] = (
            metadata.get("status") == "PASSED"
        )

        result["size_bytes"] = len(data)
        result["sha256"] = digest

        if all(checks.values()):
            result["status"] = "PASSED"

    except (
        OSError, ValueError, KeyError,
        TypeError, RuntimeError
    ) as exc:
        result["error"] = str(exc)

    result["duration_seconds"] = round(
        time.perf_counter() - start, 6
    )

    return result


def main():
    os.umask(0o077)

    start = time.perf_counter()

    print("=== FIREWALLDR BACKUP VALIDATION ===")

    files = sorted(BACKUP_DIR.glob("*.xml"))
    results = []

    for path in files:
        print("\nFile:", path.name)

        result = validate_backup(path)
        results.append(result)

        for name, passed in result["checks"].items():
            status = "PASSED" if passed else "FAILED"
            print(f"  {name}: {status}")

        if "error" in result:
            print("  Error:", result["error"])

        print("  RESULT:", result["status"])

    passed = sum(
        r["status"] == "PASSED" for r in results
    )

    failed = len(results) - passed

    status = (
        "PASSED" if files and failed == 0
        else "FAILED"
    )

    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "total_backups": len(results),
        "passed": passed,
        "failed": failed,
        "restore_tested": False,
        "status": status,
        "duration_seconds": round(
            time.perf_counter() - start, 6
        ),
        "results": results
    }

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    destination = LOG_DIR / (
        f"validation_{timestamp}.json"
    )

    with destination.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n=== VALIDATION SUMMARY ===")
    print("Total Backups:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Duration:", report["duration_seconds"], "seconds")
    print("Report:", destination)
    print("BACKUP VALIDATION:", status)

    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
