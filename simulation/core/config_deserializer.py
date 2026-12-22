import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from simulation.core.network_config import DEFAULT_RULES, ZONES


def _structure(node, fields, attributes=()):
    if sorted(child.tag for child in node) != sorted(fields):
        raise ValueError("Unexpected XML elements")
    if set(node.attrib) != set(attributes):
        raise ValueError("Unexpected XML attributes")
    if (node.text or "").strip() or any((child.tail or "").strip() for child in node):
        raise ValueError("Unexpected XML text")


def _text(node):
    if len(node) or node.attrib or node.text is None:
        raise ValueError("Invalid XML field")
    return node.text


def deserialize_snapshot(xml_data):
    if not isinstance(xml_data, bytes):
        raise TypeError("XML data must be bytes")
    if not 0 < len(xml_data) <= 5 * 1024 * 1024:
        raise ValueError("Invalid XML size")
    source = xml_data.decode("utf-8")
    if "<!DOCTYPE" in source.upper() or "<!ENTITY" in source.upper():
        raise ValueError("XML declarations not allowed")
    root = ET.fromstring(source)
    if root.tag != "firewalldr" or root.attrib != {
        "schema_version": "1", "environment": "simulation",
    }:
        raise ValueError("Invalid configuration root")
    _structure(root, ("created_at", "network", "firewall_rules"), root.attrib)
    created_at = datetime.fromisoformat(_text(root.find("created_at")))
    if created_at.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("Backup timestamp must be UTC")

    network = root.find("network")
    _structure(network, ["zone"] * len(ZONES))
    seen_zones = set()
    zone_fields = ("subnet", "gateway", "host_ip", "vmnet")
    for node in network:
        _structure(node, zone_fields, ("name",))
        name = node.attrib["name"]
        if name not in ZONES or name in seen_zones:
            raise ValueError("Invalid network zone")
        seen_zones.add(name)
        if any(_text(node.find(field)) != getattr(ZONES[name], field) for field in zone_fields):
            raise ValueError("Network mismatch")

    allowed_rules = {rule.name: rule for rule in DEFAULT_RULES}
    container = root.find("firewall_rules")
    if len(container) > len(allowed_rules):
        raise ValueError("Too many firewall rules")
    _structure(container, ["rule"] * len(container))
    restored_rules = []
    for node in container:
        fields = ("source", "destination", "protocol", "port", "action")
        _structure(node, fields, ("name",))
        expected = allowed_rules.get(node.attrib["name"])
        if expected is None or expected in restored_rules:
            raise ValueError("Unknown or duplicate firewall rule")
        for field in fields:
            value = getattr(expected, field)
            if _text(node.find(field)) != ("ANY" if value is None else str(value)):
                raise ValueError("Rule mismatch")
        restored_rules.append(expected)
    return created_at, restored_rules


def deserialize_configuration(xml_data):
    return deserialize_snapshot(xml_data)[1]

