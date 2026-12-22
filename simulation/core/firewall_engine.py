from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network

from simulation.core.network_config import ZONES, DEFAULT_RULES


@dataclass(frozen=True)
class TrafficDecision:
    action: str
    rule: str
    reason: str


class FirewallEngine:

    def __init__(self):
        self.rules = list(DEFAULT_RULES)
        self.online = True
        self.interfaces = {
            zone: True for zone in ZONES
        }

    @staticmethod
    def identify_zone(ip):
        address = IPv4Address(ip)

        for name, zone in ZONES.items():
            if address in IPv4Network(zone.subnet):
                return name

        return None

    def evaluate(self, source_ip, destination_ip,
                 protocol="TCP", port=None):

        try:
            source_ip = str(IPv4Address(source_ip))
            destination_ip = str(IPv4Address(destination_ip))
        except ValueError:
            return TrafficDecision(
                "DENY", "INVALID_IP", "Invalid IPv4 address"
            )

        protocol = str(protocol).upper()

        if protocol not in {"TCP", "UDP", "ICMP"}:
            return TrafficDecision(
                "DENY", "INVALID_PROTOCOL",
                "Unsupported protocol"
            )

        if protocol in {"TCP", "UDP"}:
            if type(port) is not int or not 1 <= port <= 65535:
                return TrafficDecision(
                    "DENY", "INVALID_PORT", "Invalid port"
                )
        elif port is not None:
            return TrafficDecision(
                "DENY", "INVALID_PORT", "ICMP has no port"
            )

        source = self.identify_zone(source_ip)
        destination_zone = self.identify_zone(destination_ip)

        if source is None or destination_zone is None:
            return TrafficDecision(
                "DENY", "UNKNOWN_NETWORK",
                "Outside simulation networks"
            )

        if source_ip != ZONES[source].host_ip:
            return TrafficDecision(
                "DENY", "UNKNOWN_HOST",
                "Source host is not registered"
            )

        if not self.online:
            return TrafficDecision(
                "DENY", "FIREWALL_OFFLINE",
                "Firewall is offline"
            )

        if not self.interfaces[source]:
            return TrafficDecision(
                "DENY", "INTERFACE_DOWN",
                f"{source} interface is offline"
            )

        if not self.interfaces[destination_zone]:
            return TrafficDecision(
                "DENY", "INTERFACE_DOWN",
                f"{destination_zone} interface is offline"
            )

        destination = destination_zone

        if destination_ip == ZONES[destination_zone].gateway:
            destination = "FIREWALL"
        elif destination_ip != ZONES[destination_zone].host_ip:
            return TrafficDecision(
                "DENY", "UNKNOWN_HOST",
                "Destination host is not registered"
            )

        if (
            source == "LAN"
            and destination_ip == ZONES["LAN"].gateway
            and protocol == "TCP"
            and port in {80, 443}
        ):
            return TrafficDecision(
                "ALLOW", "ANTI_LOCKOUT",
                "LAN management access"
            )

        for rule in self.rules:

            if rule.source != source:
                continue

            if rule.destination != destination:
                continue

            if rule.protocol not in {"ANY", protocol}:
                continue

            if rule.port is not None and rule.port != port:
                continue

            if destination == "FIREWALL":
                if destination_ip != ZONES[source].gateway:
                    continue

            return TrafficDecision(
                rule.action,
                rule.name,
                "Matched firewall rule"
            )

        return TrafficDecision(
            "DENY", "DEFAULT_DENY",
            "No matching allow rule"
        )

    def remove_rule(self, rule_name):
        before = len(self.rules)

        self.rules = [
            rule for rule in self.rules
            if rule.name != rule_name
        ]

        return len(self.rules) < before

    def set_interface(self, zone, active):
        if zone not in self.interfaces:
            raise ValueError("Unknown interface")

        if type(active) is not bool:
            raise ValueError("Interface state must be boolean")

        self.interfaces[zone] = active

    def reset(self):
        self.__init__()