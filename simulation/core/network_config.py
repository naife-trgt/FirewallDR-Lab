from dataclasses import dataclass


@dataclass(frozen=True)
class NetworkZone:
    name: str
    subnet: str
    gateway: str
    host_ip: str
    vmnet: str


ZONES = {
    "WAN": NetworkZone(
        "WAN",
        "10.10.10.0/24",
        "10.10.10.1",
        "10.10.10.10",
        "VMnet2",
    ),
    "LAN": NetworkZone(
        "LAN",
        "192.168.10.0/24",
        "192.168.10.1",
        "192.168.10.100",
        "VMnet3",
    ),
    "DMZ": NetworkZone(
        "DMZ",
        "192.168.20.0/24",
        "192.168.20.1",
        "192.168.20.10",
        "VMnet4",
    ),
}


@dataclass(frozen=True)
class FirewallRule:
    name: str
    source: str
    destination: str
    protocol: str
    port: int | None
    action: str


DEFAULT_RULES = (
    FirewallRule(
        "WAN_BLOCK_FW_HTTPS",
        "WAN", "FIREWALL", "TCP", 443, "DENY"
    ),
    FirewallRule(
        "WAN_BLOCK_LAN",
        "WAN", "LAN", "ANY", None, "DENY"
    ),
    FirewallRule(
        "WAN_BLOCK_DMZ_SSH",
        "WAN", "DMZ", "TCP", 22, "DENY"
    ),
    FirewallRule(
        "WAN_ALLOW_DMZ_HTTP",
        "WAN", "DMZ", "TCP", 80, "ALLOW"
    ),
    FirewallRule(
        "DMZ_BLOCK_LAN",
        "DMZ", "LAN", "ANY", None, "DENY"
    ),
    FirewallRule(
        "LAN_ALLOW_DMZ_SSH",
        "LAN", "DMZ", "TCP", 22, "ALLOW"
    ),
    FirewallRule(
        "LAN_ALLOW_DMZ_HTTP",
        "LAN", "DMZ", "TCP", 80, "ALLOW"
    ),
    FirewallRule(
        "LAN_ALLOW_FW_HTTPS",
        "LAN", "FIREWALL", "TCP", 443, "ALLOW"
    ),
)