import os
import fcntl
import json
import time
import hashlib
import tempfile
import importlib
import subprocess

from pathlib import Path
from datetime import datetime

validator = importlib.import_module(
    "03_backup_validation"
)

ROOT = Path.home() / "FirewallDR_Agent"
BACKUP_DIR = ROOT / "backups"
LOG_DIR = ROOT / "logs"

TARGET_DIR = Path(
    "/mnt/hgfs/automated_transfer"
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def check_transfer_channel():
    shares = subprocess.run(
        ["vmware-hgfsclient"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10
    ).stdout.splitlines()

    if "automated_transfer" not in shares:
        raise RuntimeError(
            "Required VMware share unavailable"
        )

    mount = subprocess.run(
        [
            "findmnt", "-n", "-o", "FSTYPE",
            "-T", str(TARGET_DIR)
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10
    ).stdout.strip()

    if mount != "fuse.vmhgfs-fuse":
        raise RuntimeError(
            "Target is not an HGFS filesystem"
        )

    if not TARGET_DIR.is_dir():
        raise RuntimeError(
            "Transfer directory unavailable"
        )

    if TARGET_DIR.is_symlink():
        raise RuntimeError(
            "Invalid transfer directory"
        )


def transfer_file(name, data):
    destination = TARGET_DIR / name
    expected_hash = sha256(data)

    if destination.is_symlink():
        raise RuntimeError(
            "Destination is a symbolic link"
        )

    if destination.exists():
        if not destination.is_file():
            raise RuntimeError(
                "Invalid destination file"
            )

        if sha256(destination.read_bytes()) != expected_hash:
            raise RuntimeError(
                f"Destination conflict: {name}"
            )

        return "ALREADY_VERIFIED"

    fd, temporary_name = tempfile.mkstemp(
        prefix=".firewalldr_",
        suffix=".part",
        dir=TARGET_DIR
    )

    temporary = Path(temporary_name)

    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())

        if sha256(temporary.read_bytes()) != expected_hash:
            raise RuntimeError(
                "Temporary file hash mismatch"
            )

        if destination.exists() or destination.is_symlink():
            raise RuntimeError(
                "Destination appeared during transfer"
            )

        # Publish the completed temporary file.
        # Requires a single authorized transfer writer.
        os.rename(temporary, destination)

        directory_fd = os.open(
            TARGET_DIR,
            os.O_RDONLY | os.O_DIRECTORY
        )

        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

        if sha256(destination.read_bytes()) != expected_hash:
            raise RuntimeError(
                "Destination hash mismatch"
            )

        return "TRANSFERRED"

    finally:
        temporary.unlink(missing_ok=True)


def publish_ready_marker(
    timestamp,
    backup_name,
    backup_data,
    metadata_name,
    metadata_data
):
    manifest = {
        "protocol_version": 1,
        "status": "READY",
        "backup": {
            "filename": backup_name,
            "size_bytes": len(backup_data),
            "sha256": sha256(backup_data)
        },
        "metadata": {
            "filename": metadata_name,
            "size_bytes": len(metadata_data),
            "sha256": sha256(metadata_data)
        }
    }

    for entry in (
        manifest["backup"],
        manifest["metadata"]
    ):
        destination = TARGET_DIR / entry["filename"]

        if (
            destination.is_symlink()
            or not destination.is_file()
        ):
            raise RuntimeError(
                "Ready marker source unavailable"
            )

        stored = destination.read_bytes()

        if len(stored) != entry["size_bytes"]:
            raise RuntimeError(
                "Ready marker size mismatch"
            )

        if sha256(stored) != entry["sha256"]:
            raise RuntimeError(
                "Ready marker hash mismatch"
            )

    marker_data = (
        json.dumps(
            manifest,
            indent=2,
            sort_keys=True
        ) + "\n"
    ).encode("utf-8")

    marker_name = f"backup_{timestamp}.ready"

    return transfer_file(
        marker_name,
        marker_data
    )


def transfer_backup(path):
    start = time.perf_counter()

    result = {
        "filename": path.name,
        "status": "FAILED"
    }

    try:
        validation = validator.validate_backup(path)

        if validation["status"] != "PASSED":
            raise RuntimeError(
                "Source validation failed"
            )

        timestamp = path.stem.removeprefix(
            "config-firewalldr-"
        )

        metadata_path = LOG_DIR / (
            f"backup_{timestamp}.json"
        )

        data = path.read_bytes()
        metadata_data = metadata_path.read_bytes()
        metadata = json.loads(metadata_data)

        digest = sha256(data)

        if digest != validation["sha256"]:
            raise RuntimeError(
                "Source changed after validation"
            )

        if digest != metadata["sha256"]:
            raise RuntimeError(
                "Metadata hash mismatch"
            )

        if len(data) != metadata["size_bytes"]:
            raise RuntimeError(
                "Metadata size mismatch"
            )

        if metadata["filename"] != path.name:
            raise RuntimeError(
                "Metadata filename mismatch"
            )

        if not validator.verify_encryption(data):
            raise RuntimeError(
                "Encrypted format verification failed"
            )

        result["backup_transfer"] = transfer_file(
            path.name, data
        )

        result["metadata_transfer"] = transfer_file(
            metadata_path.name,
            metadata_data
        )

        result["ready_marker"] = publish_ready_marker(
            timestamp,
            path.name,
            data,
            metadata_path.name,
            metadata_data
        )

        result["ready_protocol_version"] = 1
        result["sha256"] = digest
        result["size_bytes"] = len(data)
        result["destination_integrity"] = True
        result["status"] = "PASSED"

    except (
        OSError, RuntimeError, ValueError,
        KeyError, TypeError
    ) as exc:
        result["error"] = str(exc)

    result["duration_seconds"] = round(
        time.perf_counter() - start, 6
    )

    return result


def run_transfer():
    os.umask(0o077)

    start = time.perf_counter()

    print("=== FIREWALLDR BACKUP TRANSFER ===")

    check_transfer_channel()

    print("HGFS Connection: PASSED")

    files = sorted(BACKUP_DIR.glob("*.xml"))
    results = []

    for path in files:
        print("\nFile:", path.name)

        result = transfer_backup(path)
        results.append(result)

        for key, value in result.items():
            if key != "filename":
                print(f"  {key}: {value}")

    passed = sum(
        r["status"] == "PASSED"
        for r in results
    )

    failed = len(results) - passed

    status = (
        "PASSED"
        if files and failed == 0
        else "FAILED"
    )

    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "total_backups": len(results),
        "passed": passed,
        "failed": failed,
        "destination": str(TARGET_DIR),
        "windows_independent_validation": False,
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
        f"transfer_{timestamp}.json"
    )

    with report_path.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n=== TRANSFER SUMMARY ===")
    print("Total Backups:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Duration:", report["duration_seconds"])
    print("Report:", report_path)
    print("BACKUP TRANSFER:", status)

    return 0 if status == "PASSED" else 1


def main():
    os.umask(0o077)

    lock_path = ROOT / ".transfer.lock"

    flags = (
        os.O_CREAT
        | os.O_RDWR
        | os.O_NOFOLLOW
    )

    fd = os.open(lock_path, flags, 0o600)

    with os.fdopen(fd, "r+") as lock:
        os.fchmod(lock.fileno(), 0o600)

        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

        except BlockingIOError:
            print("Transfer lock: BUSY")
            print("BACKUP TRANSFER: BLOCKED")
            return 1

        print("Transfer lock: ACQUIRED")

        try:
            return run_transfer()

        finally:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_UN
            )

            print("Transfer lock: RELEASED")


if __name__ == "__main__":
    try:
        raise SystemExit(main())

    except (
        OSError, RuntimeError,
        subprocess.SubprocessError
    ) as exc:
        print("BACKUP TRANSFER: FAILED")
        print("Error:", exc)
        raise SystemExit(1)
