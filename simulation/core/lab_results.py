import csv
import json
from collections import Counter
from math import isfinite
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[2]
RUNS = {
    "DR-01": ("DR01_20261219_200539_694472", "WAN arayüz kaybı", False),
    "DR-02": ("DR02_20261219_225643_637134", "Firewall kural kaybı", True),
    "DR-03": ("DR03_20261220_024923_376263", "Firewall VM kaybı", True),
}


def load_lab_runs(directory=PROJECT / "results" / "metrics"):
    rows, missing = [], []
    for scenario, (run, label, used_backup) in RUNS.items():
        try:
            summary = json.loads((directory / f"{run}_summary.json").read_text(encoding="utf-8-sig"))
            with (directory / f"{run}_measurements.csv").open(encoding="utf-8-sig", newline="") as file:
                counts = Counter(row["service_status"] for row in csv.DictReader(file))
            outage = summary["observed_outage_seconds"]
            verification = summary["detection_to_confirmed_recovery_seconds"]
            if (summary["experiment"] != scenario or summary["status"] != "RECOVERY_CONFIRMED"
                    or summary["total_probes"] != sum(counts.values())
                    or summary["successful_probes"] != counts["UP"]
                    or summary["failed_probes"] != counts["DOWN"]
                    or set(counts) != {"UP", "DOWN"}
                    or not all(type(value) in (float, int) and isfinite(value)
                               for value in (outage, verification))
                    or not 0 <= outage <= verification):
                raise ValueError("Inconsistent measurement")
        except (OSError, ValueError, KeyError, TypeError, csv.Error):
            missing.append(scenario)
            continue
        rows.append({
            "Senaryo": scenario, "Felaket": label, "Kesinti (sn)": outage,
            "Doğrulama (sn)": verification, "Şifreli XML yedeği": "Evet" if used_backup else "Hayır",
            "Başarısız prob": counts["DOWN"], "Toplam prob": sum(counts.values()),
        })
    return rows, missing


def load_archive_totals(path=PROJECT / "logs" / "archive" / "archive_20261220_031522_050803.json"):
    try:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        entries = report["results"]
        if not isinstance(entries, list) or len(entries) != report["total_backups"]:
            raise ValueError("Invalid archive summary")
        checks = [value for entry in entries for value in entry["checks"].values()]
        if not checks or any(type(value) is not bool for value in checks):
            raise ValueError("Invalid archive checks")
        return report["passed"], len(entries), sum(checks), len(checks)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None

