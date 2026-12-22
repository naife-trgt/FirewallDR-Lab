import sys
import json
import time
import hashlib
import tempfile
import importlib

from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[2]

SOURCE = ROOT / "backups" / "automated_transfer"
LOG_DIR = ROOT / "logs" / "archive"

STAMP = "20261218_172937_323691"

XML_NAME = f"config-firewalldr-{STAMP}.xml"
JSON_NAME = f"backup_{STAMP}.json"
READY_NAME = f"backup_{STAMP}.ready"

EXPECTED_HASH = (
    "297ec5110c6fb6de3b81696309d5a25c"
    "28c35610dd38987bdc9bf0d3c334c3c3"
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(paths):
    return {
        str(p): sha256(p.read_bytes())
        for p in paths
    }


def run_case(archive, base, case_id, description, expected):
    case = base / case_id
    transfer = case / "transfer"
    encrypted = case / "encrypted"
    metadata = case / "metadata"

    for directory in (
        transfer, encrypted, metadata
    ):
        directory.mkdir(parents=True)

    xml = transfer / XML_NAME
    meta = transfer / JSON_NAME
    ready = transfer / READY_NAME

    for name in (
        XML_NAME, JSON_NAME, READY_NAME
    ):
        (transfer / name).write_bytes(
            (SOURCE / name).read_bytes()
        )

    archive.TRANSFER = transfer
    archive.ENCRYPTED = encrypted
    archive.METADATA = metadata

    if case_id == "RM02":
        ready.unlink()

    elif case_id == "RM03":
        meta.unlink()

    elif case_id == "RM04":
        data = bytearray(xml.read_bytes())
        data[len(data) // 2] ^= 1
        xml.write_bytes(data)

    elif case_id == "RM05":
        data = json.loads(meta.read_bytes())
        data["test_modified"] = True
        meta.write_text(
            json.dumps(data),
            encoding="utf-8"
        )

    elif case_id == "RM06":
        ready.write_bytes(b"{invalid_json")

    elif case_id == "RM08":
        ready.unlink()
        data = xml.read_bytes()
        xml.write_bytes(data[:len(data) // 2])

    start = time.perf_counter()

    result = archive.process_backup(xml)

    extra_check = True

    if case_id == "RM07":
        first = result

        files = [
            encrypted / XML_NAME,
            metadata / JSON_NAME
        ]

        if (
            first["status"] == "PASSED"
            and all(p.is_file() for p in files)
        ):
            before = snapshot(files)

            times_before = {
                str(p): p.stat().st_mtime_ns
                for p in files
            }

            result = archive.process_backup(xml)

            times_after = {
                str(p): p.stat().st_mtime_ns
                for p in files
            }

            extra_check = (
                result.get("backup_archive")
                == "ALREADY_VERIFIED"
                and result.get("metadata_archive")
                == "ALREADY_VERIFIED"
                and before == snapshot(files)
                and times_before == times_after
            )
        else:
            extra_check = False

    if expected in ("FAILED", "PENDING"):
        extra_check = (
            extra_check
            and not list(encrypted.iterdir())
            and not list(metadata.iterdir())
        )

    elif expected == "PASSED":
        extra_check = (
            extra_check
            and (encrypted / XML_NAME).is_file()
            and (metadata / JSON_NAME).is_file()
            and sha256(
                (encrypted / XML_NAME).read_bytes()
            ) == EXPECTED_HASH
        )

    passed = (
        result["status"] == expected
        and extra_check
    )

    return {
        "test_id": case_id,
        "description": description,
        "expected": expected,
        "actual": result["status"],
        "additional_checks": extra_check,
        "status": "PASSED" if passed else "FAILED",
        "duration_seconds": round(
            time.perf_counter() - start, 6
        ),
        "details": result
    }


def main():
    sys.path.insert(0, str(ROOT / "scripts" / "storage"))
    try:
        archive = importlib.import_module("04b_secure_archive")
    finally:
        sys.path.pop(0)

    start = time.perf_counter()

    source_files = [
        SOURCE / XML_NAME,
        SOURCE / JSON_NAME,
        SOURCE / READY_NAME
    ]

    archive_files = sorted(
        p for p in (
            ROOT / "backups" / "secure_archive"
        ).rglob("*")
        if p.is_file()
    )

    protected = source_files + archive_files
    before = snapshot(protected)

    if sha256(
        (SOURCE / XML_NAME).read_bytes()
    ) != EXPECTED_HASH:
        raise RuntimeError("Original backup mismatch")

    original_paths = (
        archive.TRANSFER,
        archive.ENCRYPTED,
        archive.METADATA
    )

    cases = [
        ("RM01", "Valid backup", "PASSED"),
        ("RM02", "Missing ready marker", "PENDING"),
        ("RM03", "Missing metadata", "FAILED"),
        ("RM04", "Modified XML", "FAILED"),
        ("RM05", "Modified metadata", "FAILED"),
        ("RM06", "Malformed ready marker", "FAILED"),
        ("RM07", "Repeated archival", "PASSED"),
        ("RM08", "Incomplete transfer", "PENDING")
    ]

    results = []

    try:
        with tempfile.TemporaryDirectory(
            prefix="firewalldr_ready_test_"
        ) as temp:

            for case_id, description, expected in cases:
                result = run_case(
                    archive,
                    Path(temp),
                    case_id,
                    description,
                    expected
                )

                results.append(result)

                print(
                    case_id,
                    description,
                    "| Expected:", expected,
                    "| Actual:", result["actual"],
                    "| TEST:", result["status"]
                )

    finally:
        (
            archive.TRANSFER,
            archive.ENCRYPTED,
            archive.METADATA
        ) = original_paths

    unchanged = before == snapshot(protected)

    passed = sum(
        r["status"] == "PASSED"
        for r in results
    )

    failed = len(results) - passed

    status = (
        "PASSED"
        if failed == 0 and unchanged
        else "FAILED"
    )

    report = {
        "timestamp":
            datetime.now().astimezone().isoformat(),
        "protocol_version": 1,
        "total_tests": len(results),
        "passed": passed,
        "failed": failed,
        "original_files_unchanged": unchanged,
        "restore_tested": False,
        "duration_seconds": round(
            time.perf_counter() - start, 6
        ),
        "status": status,
        "results": results
    }

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    report_path = LOG_DIR / (
        f"ready_protocol_tests_{timestamp}.json"
    )

    with report_path.open(
        "x", encoding="utf-8"
    ) as f:
        json.dump(report, f, indent=2)

    print("\n=== READY PROTOCOL TEST SUMMARY ===")
    print("Total Tests:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Original Files Unchanged:", unchanged)
    print("Duration:", report["duration_seconds"])
    print("Report:", report_path)
    print("READY PROTOCOL TESTS:", status)

    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
