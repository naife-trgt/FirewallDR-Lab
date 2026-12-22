import os
import sys
import json
import time
import fcntl
import subprocess

from pathlib import Path
from datetime import datetime

ROOT = Path.home() / "FirewallDR_Agent"
SCRIPTS = ROOT / "scripts"
LOGS = ROOT / "logs"

STAGES = [
    (
        "encrypted_backup",
        "02_encrypted_backup.py",
        ["--automated"],
        180
    ),
    (
        "backup_validation",
        "03_backup_validation.py",
        [],
        120
    ),
    (
        "backup_transfer",
        "04_backup_transfer.py",
        [],
        120
    )
]


def run_stage(name, script, arguments, timeout):
    print(f"\n=== STAGE: {name} ===", flush=True)

    start = time.perf_counter()

    result = {
        "stage": name,
        "script": script,
        "status": "FAILED",
        "exit_code": None
    }

    try:
        completed = subprocess.run(
            [
                sys.executable,
                "-u",
                str(SCRIPTS / script),
                *arguments
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
            check=False
        )

        result["exit_code"] = completed.returncode

        if completed.returncode == 0:
            result["status"] = "PASSED"

    except subprocess.TimeoutExpired:
        result["error"] = "Stage timeout"

    except OSError:
        result["error"] = "Stage execution error"

    result["duration_seconds"] = round(
        time.perf_counter() - start, 6
    )

    print(
        f"STAGE {name}: {result['status']}",
        flush=True
    )

    return result


def main():
    os.umask(0o077)

    LOGS.mkdir(exist_ok=True, mode=0o700)

    print("=== FIREWALLDR BACKUP PIPELINE ===")

    start = time.perf_counter()

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "pipeline": "automated_backup",
        "status": "FAILED",
        "stages": [],
        "windows_archive_verified": False,
        "restore_tested": False
    }

    lock_path = ROOT / ".pipeline.lock"

    with lock_path.open("a") as lock:

        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

            print("Pipeline lock: ACQUIRED")

        except BlockingIOError:
            print("Another pipeline is running")
            print("PIPELINE: FAILED")
            return 1

        if not os.environ.get("CREDENTIALS_DIRECTORY"):
            report["error"] = "Credentials unavailable"

        else:
            for name, script, arguments, timeout in STAGES:

                result = run_stage(
                    name,
                    script,
                    arguments,
                    timeout
                )

                report["stages"].append(result)

                if result["status"] != "PASSED":
                    break

            if (
                len(report["stages"]) == len(STAGES)
                and all(
                    s["status"] == "PASSED"
                    for s in report["stages"]
                )
            ):
                report["status"] = "PASSED"

        report["duration_seconds"] = round(
            time.perf_counter() - start, 6
        )

        report_path = LOGS / f"pipeline_{timestamp}.json"

        with report_path.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.flush()
            os.fsync(f.fileno())

        print("\n=== PIPELINE SUMMARY ===")

        for stage in report["stages"]:
            print(
                stage["stage"],
                stage["status"],
                stage["duration_seconds"],
                "seconds"
            )

        print("Duration:", report["duration_seconds"])
        print("Report:", report_path)
        print("PIPELINE:", report["status"])

        return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
