from functools import partial
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from simulation.ui import session_manager as session


class State(dict):
    __getattr__ = dict.__getitem__

    def __setattr__(self, name, value):
        self[name] = value


def test_private_sessions_and_explicit_reopen(monkeypatch, tmp_path, password):
    monkeypatch.setattr(session, "RUNTIME", tmp_path / "runtime")
    monkeypatch.setattr(session, "TemporaryDirectory", partial(TemporaryDirectory, dir=tmp_path))
    monkeypatch.setattr(session, "st", SimpleNamespace(session_state=State()))
    first = session.initialize_session()
    assert session.initialize_session() is first
    first["recovery"].create_backup(password)
    session.refresh_archive(first)
    assert len(first["backups"]) == 1

    code = "1" * 64
    session.open_local_archive(first, code, create=True)
    saved = first["recovery"].create_backup(password)
    first["recovery"].simulate_disaster("DR-03")

    session.st.session_state = State()
    second = session.initialize_session()
    assert second["backups"] == [] and second["recovery"].active_incident is None
    assert not second["backup"].verify_backup(saved["backup_id"])["valid"]
    with pytest.raises(ValueError, match="Unknown archive"):
        session.open_local_archive(second, "2" * 64)
    assert not second["backup"].verify_backup(saved["backup_id"])["valid"]
    session.open_local_archive(second, code)
    assert [item["backup_id"] for item in second["backups"]] == [saved["backup_id"]]
    assert len(second["monitor"].events) == 1

