import json

from simulation.core.monitoring import MonitoringEngine


def test_counters_survive_history_limit(recovery, password, tmp_path, monkeypatch):
    monkeypatch.setattr(MonitoringEngine, "MAX_EVENTS", 2)
    monitor = MonitoringEngine(tmp_path)
    for port in (80, 22):
        args = ("10.10.10.10", "192.168.20.10", "TCP", port)
        monitor.record_traffic(*args, recovery.firewall.evaluate(*args))
    monitor.record_backup(recovery.create_backup(password))
    monitor.record_incident(recovery.simulate_disaster("DR-01"))
    monitor.record_recovery(recovery.recover())
    report = json.loads(json.dumps(monitor.export_results()))
    assert report["statistics"] == {
        "total_events": 5, "traffic_requests": 2, "allowed_requests": 1, "denied_requests": 1,
        "backups_created": 1, "total_incidents": 1, "successful_recoveries": 1,
        "recovery_success_rate": 100.0,
    }
    assert [row["event_id"] for row in report["events"]] == [4, 5]
    assert len(monitor.log_path.read_text(encoding="utf-8").splitlines()) == 5


def test_sensitive_details_removed_and_disk_failure_is_nonfatal(tmp_path, password, monkeypatch):
    monitor = MonitoringEngine(tmp_path)
    monitor.log("INFO", "TEST", "Synthetic test", {"nested": [{"password": password, "count": 1}]})
    assert password not in json.dumps(monitor.export_results())
    assert password not in monitor.log_path.read_text(encoding="utf-8")
    monkeypatch.setattr(monitor, "log_path", tmp_path / "missing" / "test.jsonl")
    monitor.log("INFO", "TEST", "Synthetic test")
    assert monitor.disk_log_error and monitor.get_statistics()["total_events"] == 2

