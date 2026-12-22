from datetime import datetime, timedelta, timezone
from threading import Event, Thread

from simulation.core.scheduler import BackupSchedule


def test_schedule_pause_retry_and_stop(recovery, password):
    schedule = BackupSchedule()
    at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    schedule.start(15, password, now=at)
    assert schedule.countdown(at) == 15 and schedule.tick(recovery, now=at) is None
    due = at + timedelta(seconds=15)
    recovery.simulate_disaster("DR-02")
    assert schedule.tick(recovery, now=due) is None
    assert not schedule.history and schedule.countdown(due) == 0
    # Use a fresh healthy simulation to test due execution and scheduling.
    recovery.active_incident = None
    recovery.firewall.reset()
    assert schedule.tick(recovery, now=due)
    assert schedule.tick(recovery, now=due) is None
    recovery.firewall.online = False
    assert schedule.tick(recovery, now=due + timedelta(seconds=15)) is None
    assert schedule.successes == schedule.failures == 1
    assert schedule.last_backup_at == due
    assert password not in repr(schedule.history)
    schedule.stop()
    assert not schedule.enabled and schedule._password is None and schedule.countdown() is None


def test_concurrent_backup_is_rejected(recovery, engine, password, monkeypatch):
    entered, release = Event(), Event()
    calls = []

    def create(firewall, supplied_password):
        calls.append(firewall.online)
        entered.set()
        assert release.wait(5)
        return {"backup_id": "synthetic"}

    monkeypatch.setattr(engine, "create_backup", create)
    worker = Thread(target=recovery.create_backup, args=(password,))
    worker.start()
    try:
        assert entered.wait(5)
        import pytest
        with pytest.raises(RuntimeError, match="operation is active"):
            recovery.create_backup(password)
    finally:
        release.set()
        worker.join(5)
    assert calls == [True] and not worker.is_alive()

