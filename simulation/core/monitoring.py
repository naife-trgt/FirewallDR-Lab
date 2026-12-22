import json
from collections import Counter, deque
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4


def _safe_details(data):
    if isinstance(data, dict):
        return {
            key: _safe_details(value) for key, value in data.items()
            if not any(word in key.lower() for word in (
                "password", "parola", "secret", "token", "private_key", "access_code",
            ))
        }
    if isinstance(data, (list, tuple)):
        return [_safe_details(value) for value in data]
    return data


class MonitoringEngine:
    LEVELS = {"INFO", "SUCCESS", "WARNING", "ERROR"}
    MAX_EVENTS = 1000
    MAX_RECOVERIES = 200
    MAX_LOG_BYTES = 2 * 1024 * 1024

    def __init__(self, log_dir=None, *, persist=True):
        self.session_id = uuid4().hex
        self.log_path = None
        if persist:
            directory = Path(log_dir or Path(__file__).resolve().parents[1] / "runtime" / "logs")
            directory.mkdir(parents=True, exist_ok=True)
            self.log_path = directory / f"session_{self.session_id}.jsonl"
        self.events = deque(maxlen=self.MAX_EVENTS)
        self.recovery_results = deque(maxlen=self.MAX_RECOVERIES)
        self._counts = Counter()
        self._lock = RLock()
        self.disk_log_error = False

    def log(self, level, event, message, details=None):
        if level not in self.LEVELS:
            raise ValueError("Invalid log level")
        with self._lock:
            record = {
                "event_id": self._counts["events"] + 1,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "session_id": self.session_id,
                "environment": "simulation",
                "level": level,
                "event": event,
                "message": message,
                "details": _safe_details(details or {}),
            }
            line = (json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
            if self.log_path is not None:
                try:
                    mode = "ab" if self._counts["events"] else "xb"
                    if self.log_path.is_symlink():
                        raise OSError("Invalid log file")
                    with self.log_path.open(mode) as file:
                        if file.tell() + len(line) <= self.MAX_LOG_BYTES:
                            file.write(line)
                except OSError:
                    self.disk_log_error = True
            self.events.append(record)
            self._counts["events"] += 1
            self._counts[event] += 1
            if event == "TRAFFIC_DECISION":
                self._counts[record["details"]["action"]] += 1
            return deepcopy(record)

    def record_traffic(self, source, destination, protocol, port, decision):
        return self.log(
            "SUCCESS" if decision.action == "ALLOW" else "WARNING",
            "TRAFFIC_DECISION", f"{source} → {destination} {decision.action}",
            {"source": source, "destination": destination, "protocol": protocol,
             "port": port, "action": decision.action, "rule": decision.rule, "reason": decision.reason},
        )

    def record_backup(self, result, *, automatic=False):
        details = {key: result[key] for key in (
            "backup_id", "sha256", "size_bytes", "rule_count", "duration_seconds",
        )}
        details["automatic"] = automatic
        return self.log("SUCCESS", "BACKUP_CREATED", "Şifreli yedek oluşturuldu.", details)

    def record_incident(self, result):
        return self.log("ERROR", "DISASTER_INJECTED", "Simülasyonda hizmet kesildi.", {
            key: result[key] for key in ("scenario", "service_available", "rule_count")
        })

    def record_recovery(self, result):
        safe = {key: result[key] for key in (
            "scenario", "status", "service_available", "restored_rule_count", "rule_integrity",
            "observed_outage_seconds", "verification_elapsed_seconds", "recovery_duration_seconds",
            "backup_age_seconds", "configuration_loss_rules", "backup_used", "environment",
        )}
        with self._lock:
            record = self.log("SUCCESS", "RECOVERY_COMPLETED", "Hizmet kurtarıldı.", safe)
            self.recovery_results.append(safe)
            return record

    def get_statistics(self):
        with self._lock:
            counts = self._counts
            incidents, recoveries = counts["DISASTER_INJECTED"], counts["RECOVERY_COMPLETED"]
            return {
                "total_events": counts["events"],
                "traffic_requests": counts["TRAFFIC_DECISION"],
                "allowed_requests": counts["ALLOW"],
                "denied_requests": counts["DENY"],
                "backups_created": counts["BACKUP_CREATED"],
                "total_incidents": incidents,
                "successful_recoveries": recoveries,
                "recovery_success_rate": round(recoveries / incidents * 100, 2) if incidents else None,
            }

    def export_results(self):
        with self._lock:
            return {
                "session_id": self.session_id,
                "environment": "simulation",
                "statistics": self.get_statistics(),
                "recovery_results": deepcopy(list(self.recovery_results)),
                "events": deepcopy(list(self.events)),
            }

