import os
import re
import json
import time
import base64
import hashlib

from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[2]

TRANSFER = ROOT / "backups" / "automated_transfer"
ARCHIVE = ROOT / "backups" / "secure_archive"

ENCRYPTED = ARCHIVE / "encrypted"
METADATA = ARCHIVE / "metadata"

LOG_DIR = ROOT / "logs" / "archive"

MAX_BYTES = 50 * 1024 * 1024

NAME_PATTERN = re.compile(
    r"config-firewalldr-(\d{8}_\d{6}_\d{6})\.xml"
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_encryption(data):
    lower = data.lower()

    if any(marker in lower for marker in (
        b"<pfsense>",
        b"<?xml",
        b"<html"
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
            encoded,
            validate=True
        )

        return (
            decoded.startswith(b"Salted__")
            and len(decoded) > 16
        )

    except ValueError:
        return False


def read_checked(path, limit):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Invalid source file")

    if path.is_junction():
        raise RuntimeError("Invalid source junction")

    with path.open("rb") as f:
        data = f.read(limit + 1)

    if not data or len(data) > limit:
        raise RuntimeError("Invalid file size")

    return data


def archive_file(destination, data):
    expected_hash = sha256(data)

    if destination.is_symlink():
        raise RuntimeError("Invalid destination link")

    if destination.exists():
        existing = read_checked(
            destination, MAX_BYTES
        )

        if sha256(existing) != expected_hash:
            raise RuntimeError(
                "Archive conflict: " + destination.name
            )

        return "ALREADY_VERIFIED"

    created = False

    try:
        with destination.open("xb") as f:
            created = True
            f.write(data)
            f.flush()
            os.fsync(f.fileno())

        stored = read_checked(
            destination, MAX_BYTES
        )

        if sha256(stored) != expected_hash:
            raise RuntimeError("Archive hash mismatch")

        return "ARCHIVED"

    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise


def verify_ready_marker(
    manifest,
    backup_name,
    backup_data,
    metadata_name,
    metadata_data
):
    if not isinstance(manifest, dict):
        raise RuntimeError("Invalid ready manifest")

    if type(manifest.get("protocol_version")) is not int:
        raise RuntimeError("Invalid protocol version")

    if manifest["protocol_version"] != 1:
        raise RuntimeError("Unsupported protocol version")

    if manifest.get("status") != "READY":
        raise RuntimeError("Invalid ready status")

    checks = {
        "ready_protocol": True
    }

    for label, name, data in (
        ("backup", backup_name, backup_data),
        ("metadata", metadata_name, metadata_data)
    ):
        entry = manifest.get(label)

        if not isinstance(entry, dict):
            raise RuntimeError(
                "Invalid manifest entry: " + label
            )

        checks[f"ready_{label}_filename"] = (
            entry.get("filename") == name
        )

        checks[f"ready_{label}_size"] = (
            type(entry.get("size_bytes")) is int
            and entry["size_bytes"] == len(data)
        )

        checks[f"ready_{label}_sha256"] = (
            entry.get("sha256") == sha256(data)
        )

    return checks


def process_backup(path):
    start = time.perf_counter()

    result = {
        "filename": path.name,
        "status": "FAILED"
    }

    try:
        match = NAME_PATTERN.fullmatch(path.name)

        if not match:
            raise RuntimeError("Invalid backup filename")

        timestamp = match.group(1)

        metadata_name = f"backup_{timestamp}.json"
        metadata_path = TRANSFER / metadata_name

        marker_path = TRANSFER / (
            f"backup_{timestamp}.ready"
        )

        if (
            not marker_path.exists()
            and not marker_path.is_symlink()
        ):
            result["status"] = "PENDING"
            result["reason"] = "Ready marker unavailable"
            result["duration_seconds"] = round(
                time.perf_counter() - start, 6
            )
            return result

        marker_data = read_checked(
            marker_path, 16384
        )

        manifest = json.loads(marker_data)

        data = read_checked(path, MAX_BYTES)

        metadata_data = read_checked(
            metadata_path, 1024 * 1024
        )

        metadata = json.loads(metadata_data)

        if not isinstance(metadata, dict):
            raise RuntimeError("Invalid backup metadata")

        ready_checks = verify_ready_marker(
            manifest,
            path.name,
            data,
            metadata_name,
            metadata_data
        )

        digest = sha256(data)

        checks = {
            "filename_match":
                metadata.get("filename") == path.name,

            "size_match":
                metadata.get("size_bytes") == len(data),

            "sha256_match":
                metadata.get("sha256") == digest,

            "encrypted_format":
                verify_encryption(data),

            "source_status":
                metadata.get("status") == "PASSED",

            "source_tls_verified":
                metadata.get("tls_verified") is True,

            "source_integrity_verified":
                metadata.get("integrity_verified") is True
        }

        checks.update(ready_checks)

        result["checks"] = checks

        if not all(checks.values()):
            raise RuntimeError(
                "Independent Windows validation failed"
            )

        result["backup_archive"] = archive_file(
            ENCRYPTED / path.name,
            data
        )

        result["metadata_archive"] = archive_file(
            METADATA / metadata_name,
            metadata_data
        )

        result["sha256"] = digest
        result["size_bytes"] = len(data)
        result["status"] = "PASSED"

    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError
    ) as exc:
        result["error"] = str(exc)

    result["duration_seconds"] = round(
        time.perf_counter() - start, 6
    )

    return result


def main():
    start = time.perf_counter()

    print("=== FIREWALLDR SECURE ARCHIVE ===")

    for directory in (
        TRANSFER, ARCHIVE, ENCRYPTED,
        METADATA, LOG_DIR
    ):
        if (
            not directory.is_dir()
            or directory.is_symlink()
            or directory.is_junction()
        ):
            raise RuntimeError(
                f"Invalid directory: {directory}"
            )

    files = sorted(TRANSFER.glob("*.xml"))
    results = []

    for path in files:
        result = process_backup(path)
        results.append(result)

        print("\nFile:", path.name)

        for key, value in result.get(
            "checks", {}
        ).items():
            print(
                f"  {key}:",
                "PASSED" if value else "FAILED"
            )

        for key in (
            "backup_archive",
            "metadata_archive",
            "sha256",
            "size_bytes",
            "reason",
            "error"
        ):
            if key in result:
                print(f"  {key}: {result[key]}")

        print("  RESULT:", result["status"])

    passed = sum(
        r["status"] == "PASSED"
        for r in results
    )

    failed = sum(
        r["status"] == "FAILED"
        for r in results
    )

    pending = sum(
        r["status"] == "PENDING"
        for r in results
    )

    if failed:
        status = "FAILED"
    elif pending or not files:
        status = "PENDING"
    else:
        status = "PASSED"

    report = {
        "timestamp":
            datetime.now().astimezone().isoformat(),

        "total_backups": len(results),
        "passed": passed,
        "failed": failed,
        "pending": pending,
        "ready_protocol_version": 1,

        "windows_independent_validation":
            status == "PASSED",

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

    report_path = LOG_DIR / (
        f"archive_{timestamp}.json"
    )

    with report_path.open(
        "x", encoding="utf-8"
    ) as f:
        json.dump(report, f, indent=2)

    print("\n=== ARCHIVE SUMMARY ===")
    print("Total Backups:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Pending:", pending)
    print("Duration:", report["duration_seconds"])
    print("Report:", report_path)
    print("SECURE ARCHIVE:", status)

    if status == "PASSED":
        return 0

    if status == "PENDING":
        return 2

    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())

    except (OSError, RuntimeError) as exc:
        print("SECURE ARCHIVE: FAILED")
        print("Error:", exc)
        raise SystemExit(1)