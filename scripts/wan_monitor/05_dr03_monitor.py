import csv
import json
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).parent
URL = "http://192.168.20.10/health"
RUN_ID = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
CSV_PATH = ROOT / f"DR03_{RUN_ID}_measurements.csv"
JSON_PATH = ROOT / f"DR03_{RUN_ID}_summary.json"

start = time.monotonic()
first_failure = None
last_healthy = None
first_recovery = None
confirmed_recovery = None
success_streak = 0
baseline_streak = 0
baseline_ready = False
rows = []
status = "INCOMPLETE"

print("=== DR-03 FIREWALL VM LOSS MONITOR ===", flush=True)

with CSV_PATH.open("x", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow([
        "timestamp_utc", "elapsed_seconds",
        "service_status", "latency_ms", "error"
    ])

    try:
        while time.monotonic() - start < 3600:
            probe_start = time.monotonic()
            error = ""

            try:
                with urllib.request.urlopen(URL, timeout=1) as response:
                    body = json.loads(response.read())
                    healthy = (
                        response.status == 200
                        and body.get("status") == "healthy"
                    )
            except Exception as exc:
                healthy = False
                error = type(exc).__name__

            now = time.monotonic()
            elapsed = now - start
            latency = (now - probe_start) * 1000
            state = "UP" if healthy else "DOWN"

            row = [
                datetime.now(timezone.utc).isoformat(),
                round(elapsed, 6),
                state,
                round(latency, 3),
                error
            ]

            writer.writerow(row)
            file.flush()
            rows.append(row)

            print(
                f"{elapsed:8.2f}s | {state:4} | "
                f"{latency:8.2f} ms",
                flush=True
            )

            if not baseline_ready:
                baseline_streak = baseline_streak + 1 if healthy else 0

                if baseline_streak >= 5:
                    baseline_ready = True
                    last_healthy = now
                    print("BASELINE READY", flush=True)

            elif first_failure is None:
                if healthy:
                    last_healthy = now
                else:
                    first_failure = now
                    print("FAILURE DETECTED", flush=True)

            elif healthy:
                if success_streak == 0:
                    first_recovery = now

                success_streak += 1

                if success_streak >= 3:
                    confirmed_recovery = now
                    status = "RECOVERY_CONFIRMED"
                    print("RECOVERY CONFIRMED", flush=True)
                    break
            else:
                success_streak = 0
                first_recovery = None

            time.sleep(max(0, 1 - (time.monotonic() - probe_start)))

    except KeyboardInterrupt:
        status = "ABORTED"

summary = {
    "experiment": "DR-03",
    "run_id": RUN_ID,
    "scenario": "Firewall VM loss and encrypted XML restoration on recovery VM",
    "observer": "WAN Client",
    "target": URL,
    "status": status,
    "total_probes": len(rows),
    "successful_probes": sum(r[2] == "UP" for r in rows),
    "failed_probes": sum(r[2] == "DOWN" for r in rows),
    "baseline_ready": baseline_ready,
    "observed_outage_seconds": (
        round(first_recovery - first_failure, 6)
        if confirmed_recovery is not None else None
    ),
    "detection_to_confirmed_recovery_seconds": (
        round(confirmed_recovery - first_failure, 6)
        if confirmed_recovery is not None else None
    ),
    "last_healthy_to_first_failure_seconds": (
        round(first_failure - last_healthy, 6)
        if first_failure is not None and last_healthy is not None
        else None
    ),
    "measurement_file": CSV_PATH.name
}

with JSON_PATH.open("x", encoding="utf-8") as file:
    json.dump(summary, file, indent=4)

print(json.dumps(summary, indent=4))
print("CSV:", CSV_PATH)
print("JSON:", JSON_PATH)



