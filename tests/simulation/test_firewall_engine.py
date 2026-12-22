import pytest

from simulation.core.firewall_engine import FirewallEngine
from simulation.core.network_config import DEFAULT_RULES


@pytest.fixture
def firewall():
    return FirewallEngine()


@pytest.mark.parametrize(
    "source,destination,protocol,port,action,rule",
    [
        ("10.10.10.10", "192.168.20.10", "TCP", 80,
         "ALLOW", "WAN_ALLOW_DMZ_HTTP"),

        ("10.10.10.10", "192.168.20.10", "TCP", 22,
         "DENY", "WAN_BLOCK_DMZ_SSH"),

        ("10.10.10.10", "192.168.10.100", "ICMP", None,
         "DENY", "WAN_BLOCK_LAN"),

        ("10.10.10.10", "10.10.10.1", "TCP", 443,
         "DENY", "WAN_BLOCK_FW_HTTPS"),

        ("192.168.20.10", "192.168.10.100", "ICMP", None,
         "DENY", "DMZ_BLOCK_LAN"),

        ("192.168.10.100", "192.168.20.10", "TCP", 80,
         "ALLOW", "LAN_ALLOW_DMZ_HTTP"),

        ("192.168.10.100", "192.168.20.10", "TCP", 22,
         "ALLOW", "LAN_ALLOW_DMZ_SSH"),

        ("192.168.10.100", "192.168.10.1", "TCP", 443,
         "ALLOW", "ANTI_LOCKOUT"),

        ("192.168.10.100", "192.168.10.1", "TCP", 80,
         "ALLOW", "ANTI_LOCKOUT"),

        ("192.168.10.100", "10.10.10.10", "ICMP", None,
         "DENY", "DEFAULT_DENY"),

        ("10.10.10.10", "192.168.20.10", "TCP", 8080,
         "DENY", "DEFAULT_DENY"),

        ("10.10.10.10", "192.168.20.10", "UDP", 80,
         "DENY", "DEFAULT_DENY"),

        ("10.10.10.99", "192.168.20.10", "TCP", 80,
         "DENY", "UNKNOWN_HOST"),

        ("10.10.10.10", "192.168.20.99", "TCP", 80,
         "DENY", "UNKNOWN_HOST"),

        ("8.8.8.8", "192.168.20.10", "TCP", 80,
         "DENY", "UNKNOWN_NETWORK"),

        ("invalid", "192.168.20.10", "TCP", 80,
         "DENY", "INVALID_IP"),

        ("10.10.10.10", "192.168.20.10", "FTP", 21,
         "DENY", "INVALID_PROTOCOL"),

        ("10.10.10.10", "192.168.20.10", "TCP", 70000,
         "DENY", "INVALID_PORT"),

        ("10.10.10.10", "192.168.20.10", "ICMP", 80,
         "DENY", "INVALID_PORT"),

        ("10.10.10.10", "192.168.20.10", "TCP", None,
         "DENY", "INVALID_PORT"),
    ],
)
def test_traffic_policy(
    firewall, source, destination,
    protocol, port, action, rule
):
    result = firewall.evaluate(
        source, destination, protocol, port
    )

    assert result.action == action
    assert result.rule == rule


def test_initial_configuration(firewall):
    assert firewall.online is True
    assert len(firewall.rules) == 8
    assert tuple(firewall.rules) == DEFAULT_RULES
    assert all(firewall.interfaces.values())


def test_wan_interface_failure(firewall):
    firewall.set_interface("WAN", False)

    result = firewall.evaluate(
        "10.10.10.10", "192.168.20.10", "TCP", 80
    )

    assert result.action == "DENY"
    assert result.rule == "INTERFACE_DOWN"


def test_wan_interface_recovery(firewall):
    firewall.set_interface("WAN", False)
    firewall.set_interface("WAN", True)

    result = firewall.evaluate(
        "10.10.10.10", "192.168.20.10", "TCP", 80
    )

    assert result.action == "ALLOW"


def test_dmz_interface_failure(firewall):
    firewall.set_interface("DMZ", False)

    result = firewall.evaluate(
        "10.10.10.10", "192.168.20.10", "TCP", 80
    )

    assert result.action == "DENY"
    assert result.rule == "INTERFACE_DOWN"


def test_firewall_rule_loss(firewall):
    removed = firewall.remove_rule("WAN_ALLOW_DMZ_HTTP")

    assert removed is True
    assert len(firewall.rules) == 7

    result = firewall.evaluate(
        "10.10.10.10", "192.168.20.10", "TCP", 80
    )

    assert result.action == "DENY"
    assert result.rule == "DEFAULT_DENY"


def test_firewall_vm_failure(firewall):
    firewall.online = False

    result = firewall.evaluate(
        "10.10.10.10", "192.168.20.10", "TCP", 80
    )

    assert result.action == "DENY"
    assert result.rule == "FIREWALL_OFFLINE"


def test_configuration_reset(firewall):
    firewall.online = False
    firewall.set_interface("WAN", False)
    firewall.remove_rule("WAN_ALLOW_DMZ_HTTP")

    firewall.reset()

    assert firewall.online is True
    assert all(firewall.interfaces.values())
    assert tuple(firewall.rules) == DEFAULT_RULES


def test_unknown_rule_removal(firewall):
    assert firewall.remove_rule("UNKNOWN_RULE") is False
    assert len(firewall.rules) == 8


def test_invalid_interface(firewall):
    with pytest.raises(ValueError):
        firewall.set_interface("UNKNOWN", False)


def test_invalid_interface_state(firewall):
    with pytest.raises(ValueError):
        firewall.set_interface("WAN", "offline")