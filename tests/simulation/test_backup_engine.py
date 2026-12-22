import json
import os

import pytest

from simulation.core.backup_engine import BackupEngine
from simulation.core.config_deserializer import deserialize_configuration


def test_create_discover_read_after_restart(engine, recovery, password):
    first = recovery.create_backup(password)
    second = recovery.create_backup(password)
    restarted = BackupEngine(engine.archive_dir)
    valid, invalid = restarted.discover()
    assert invalid == []
    assert [item["backup_id"] for item in valid] == [second["backup_id"], first["backup_id"]]
    assert restarted.verify_backup(first["backup_id"])["valid"]
    assert deserialize_configuration(restarted.read_backup(first["backup_id"], password)) == recovery.firewall.rules


@pytest.mark.parametrize("backup_id", ["", "..", "../other", "C:/other", "0", 123])
def test_invalid_id(engine, backup_id):
    with pytest.raises(ValueError):
        engine.get_backup_directory(backup_id)
    assert not engine.verify_backup(backup_id)["valid"]


@pytest.mark.parametrize("failure", [
    "sha", "missing", "bad-json", "wrong-type", "wrong-schema", "extra-field", "duplicate", "hardlink",
])
def test_bad_archive_classification(engine, recovery, password, tmp_path, failure):
    item = recovery.create_backup(password)
    backup_id = item["backup_id"]
    folder = engine.get_backup_directory(backup_id)
    path = folder / "metadata.json"
    if failure == "sha":
        payload = folder / "backup.enc"
        data = payload.read_bytes()
        payload.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        assert not engine.verify_backup(backup_id)["checks"]["sha256_match"]
    elif failure == "missing":
        path.unlink()
    elif failure == "bad-json":
        path.write_text("{", encoding="utf-8")
    elif failure == "hardlink":
        target = tmp_path / "external.json"
        path.rename(target)
        try:
            os.link(target, path)
        except PermissionError:
            pytest.skip("Host does not permit creating hard links")
    elif failure == "wrong-type":
        path.write_text("[]", encoding="utf-8")
    else:
        metadata = json.loads(path.read_bytes())
        if failure == "duplicate":
            path.write_text('{"schema_version": 1,' + json.dumps(metadata)[1:], encoding="utf-8")
        else:
            if failure == "extra-field":
                metadata["unexpected"] = "synthetic"
            else:
                metadata["kdf_iterations"] = 0
            path.write_text(json.dumps(metadata), encoding="utf-8")
    assert engine.discover() == ([], [backup_id])


def test_symlink_archive_file(engine, recovery, password, tmp_path):
    item = recovery.create_backup(password)
    path = engine.get_backup_directory(item["backup_id"]) / "backup.enc"
    other = tmp_path / "external.enc"
    path.rename(other)
    try:
        path.symlink_to(other)
    except OSError:
        pytest.skip("Host does not permit creating symlinks")
    assert not engine.verify_backup(item["backup_id"])["valid"]


def test_failure_leaves_no_published_archive(engine, recovery, password, monkeypatch):
    def fail(path, data):
        raise OSError("synthetic write failure")
    monkeypatch.setattr(engine, "write_exclusive", fail)
    with pytest.raises(OSError):
        recovery.create_backup(password)
    assert list(engine.archive_dir.iterdir()) == []


def test_quota_preserves_existing_backup(engine, recovery, password, monkeypatch):
    monkeypatch.setattr("simulation.core.backup_engine.MAX_BACKUPS", 1)
    recovery.create_backup(password)
    with pytest.raises(RuntimeError, match="capacity"):
        recovery.create_backup(password)
    assert len(engine.discover()[0]) == 1

