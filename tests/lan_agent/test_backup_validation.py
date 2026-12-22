import os
import json
import time
import shutil
import hashlib
import tempfile
from importlib.util import module_from_spec, spec_from_file_location

from pathlib import Path
from datetime import datetime

ROOT = Path.home() / "FirewallDR_Agent"

SOURCE = ROOT / "backups" / (
    "config-firewalldr-20261218_172937_323691.xml"
)

SOURCE_LOG = ROOT / "logs" / (
    "backup_20261218_172937_323691.json"
)

EXPECTED_HASH = (
    "297ec5110c6fb6de3b81696309d5a25c"
    "28c35610dd38987bdc9bf0d3c334c3c3"
)


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def main():
    validator_file = ROOT / "scripts" / "03_backup_validation.py"
    if not validator_file.is_file():
        raise FileNotFoundError(f"LAN agent test requires the deployed validator at {validator_file}")
    spec = spec_from_file_location("firewalldr_lab_validator", validator_file)
    validator = module_from_spec(spec)
    spec.loader.exec_module(validator)

    os.umask(0o077)

    start = time.perf_counter()

    print("=== CONTROLLED BACKUP VALIDATION TESTS ===")

    original_hash = sha256(SOURCE)

    if original_hash != EXPECTED_HASH:
        raise RuntimeError(
            "Original backup hash mismatch"
        )

    original_log_hash = sha256(SOURCE_LOG)

    print("Original Backup Integrity: PASSED")

    scenarios = [
        ("T01", "Valid backup", "PASSED", None),
        ("T02", "Modified byte", "FAILED", "sha256_match"),
        ("T03", "Truncated backup", "FAILED", "size_match"),
        ("T04", "Incorrect reference hash", "FAILED", "sha256_match"),
        ("T05", "Insecure permissions", "FAILED", "permissions_600"),
        ("T06", "Missing metadata", "FAILED", "metadata_exists"),
        ("T07", "Unencrypted XML", "FAILED", "encrypted_format")
    ]

    results = []
    original_log_dir = validator.LOG_DIR

    try:
        with tempfile.TemporaryDirectory(
            prefix="firewalldr_test_"
        ) as temp:

            for test_id, name, expected, failed_check in scenarios:

                case_dir = Path(temp) / test_id
                case_dir.mkdir(mode=0o700)

                backup = case_dir / SOURCE.name
                metadata = case_dir / SOURCE_LOG.name

                shutil.copy2(SOURCE, backup)
                shutil.copy2(SOURCE_LOG, metadata)

                backup.chmod(0o600)
                metadata.chmod(0o600)

                if test_id == "T02":
                    data = bytearray(backup.read_bytes())
                    data[len(data) // 2] ^= 1
                    backup.write_bytes(data)

                elif test_id == "T03":
                    data = backup.read_bytes()
                    backup.write_bytes(
                        data[:len(data) // 2]
                    )

                elif test_id == "T04":
                    info = json.loads(
                        metadata.read_text()
                    )
                    info["sha256"] = "0" * 64
                    metadata.write_text(
                        json.dumps(info)
                    )

                elif test_id == "T05":
                    backup.chmod(0o644)

                elif test_id == "T06":
                    metadata.unlink()

                elif test_id == "T07":
                    backup.write_bytes(
                        b"<?xml version='1.0'?>"
                        b"<pfsense></pfsense>"
                    )

                    info = json.loads(
                        metadata.read_text()
                    )

                    info["size_bytes"] = (
                        backup.stat().st_size
                    )

                    info["sha256"] = sha256(backup)

                    metadata.write_text(
                        json.dumps(info)
                    )

                validator.LOG_DIR = case_dir

                result = validator.validate_backup(
                    backup
                )

                actual = result["status"]

                passed = (
                    actual == expected
                    and (
                        failed_check is None
                        or result["checks"].get(
                            failed_check
                        ) is False
                    )
                )

                record = {
                    "test_id": test_id,
                    "scenario": name,
                    "expected": expected,
                    "actual": actual,
                    "test_passed": passed,
                    "expected_failed_check": failed_check,
                    "checks": result["checks"],
                    "duration_seconds": result[
                        "duration_seconds"
                    ]
                }

                results.append(record)

                print(f"\n{test_id}: {name}")
                print("Expected:", expected)
                print("Actual:", actual)
                print(
                    "TEST RESULT:",
                    "PASSED" if passed else "FAILED"
                )

    finally:
        validator.LOG_DIR = original_log_dir

    original_unchanged = (
        sha256(SOURCE) == original_hash
        and sha256(SOURCE_LOG) == original_log_hash
    )

    passed = sum(
        r["test_passed"] for r in results
    )

    status = (
        "PASSED"
        if passed == len(scenarios)
        and original_unchanged
        else "FAILED"
    )

    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "total_tests": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "original_files_unchanged": original_unchanged,
        "duration_seconds": round(
            time.perf_counter() - start, 6
        ),
        "status": status,
        "results": results
    }

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    report_path = ROOT / "logs" / (
        f"validation_tests_{timestamp}.json"
    )

    with report_path.open("x") as f:
        json.dump(report, f, indent=2)

    print("\n=== TEST SUMMARY ===")
    print("Total Tests:", len(results))
    print("Passed:", passed)
    print("Failed:", len(results) - passed)
    print("Original Files Unchanged:", original_unchanged)
    print("Duration:", report["duration_seconds"])
    print("Report:", report_path)
    print("VALIDATION TEST SUITE:", status)

    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
