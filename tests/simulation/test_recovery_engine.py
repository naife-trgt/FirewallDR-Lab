from copy import deepcopy
import xml.etree.ElementTree as ET

import pytest
from cryptography.exceptions import InvalidTag

from simulation.core.config_serializer import serialize_configuration
from simulation.core.network_config import DEFAULT_RULES


@pytest.mark.parametrize(("scenario", "count"), [("DR-01", 8), ("DR-02", 7), ("DR-03", 0)])
def test_scenario_behaviour(recovery, password, scenario, count):
    original = recovery.firewall
    backup = recovery.create_backup(password)["backup_id"] if scenario != "DR-01" else None
    incident = recovery.simulate_disaster(scenario)
    assert incident["rule_count"] == count
    assert not recovery.check_service()
    with pytest.raises(RuntimeError, match="already active"):
        recovery.simulate_disaster("DR-01")
    with pytest.raises(RuntimeError, match="active incident"):
        recovery.create_backup(password)
    result = recovery.recover(backup, password)
    assert recovery.check_service() and recovery.active_incident is None
    assert tuple(recovery.firewall.rules) == DEFAULT_RULES
    assert (recovery.firewall is not original) == (scenario == "DR-03")
    assert result["rule_integrity"] and result["configuration_loss_rules"] == 0
    assert result["backup_used"] == (scenario != "DR-01")
    assert (result["backup_age_seconds"] is None) == (scenario == "DR-01")
    assert result["verification_elapsed_seconds"] >= result["observed_outage_seconds"]


@pytest.mark.parametrize(("scenario", "failure", "error"), [
    ("DR-02", "password", InvalidTag), ("DR-03", "password", InvalidTag),
    ("DR-02", "broken", ValueError), ("DR-03", "broken", ValueError),
    ("DR-03", "xml", ET.ParseError), ("DR-02", "reordered", ValueError),
    ("DR-03", "incomplete", ValueError),
])
def test_failed_recovery_preserves_state(recovery, engine, password, monkeypatch, scenario, failure, error):
    backup_id = recovery.create_backup(password)["backup_id"]
    if failure == "broken":
        (engine.get_backup_directory(backup_id) / "backup.enc").write_bytes(b"damaged")
    elif failure in {"incomplete", "reordered", "xml"}:
        if failure == "reordered":
            recovery.firewall.rules.reverse()
        elif failure == "incomplete":
            recovery.firewall.rules.pop()
        xml = b"<broken" if failure == "xml" else serialize_configuration(recovery.firewall)
        recovery.firewall.rules = list(DEFAULT_RULES)
        monkeypatch.setattr(engine, "read_backup", lambda *_: xml)
    recovery.simulate_disaster(scenario)
    old = recovery.firewall
    old_values = deepcopy(vars(old))
    with pytest.raises(error):
        recovery.recover(backup_id, ("wrong-" + password) if failure == "password" else password)
    assert recovery.firewall is old
    assert vars(old) == old_values
    assert recovery.active_incident == scenario
    assert not recovery.check_service()


def test_post_commit_verification_failure_rolls_back(recovery, monkeypatch):
    recovery.simulate_disaster("DR-01")
    firewall = recovery.firewall
    monkeypatch.setattr(recovery, "check_service", lambda: False)
    with pytest.raises(RuntimeError, match="verification failed"):
        recovery.recover()
    assert recovery.firewall is firewall
    assert firewall.interfaces["WAN"] is False
    assert recovery.active_incident == "DR-01"

