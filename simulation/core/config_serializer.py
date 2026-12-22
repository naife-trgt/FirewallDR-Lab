import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from simulation.core.network_config import ZONES


def serialize_configuration(firewall, *, created_at=None):

    root = ET.Element(
        "firewalldr",
        {
            "schema_version": "1",
            "environment": "simulation",
        },
    )

    ET.SubElement(root, "created_at").text = (
        (created_at or datetime.now(timezone.utc)).isoformat()
    )

    network = ET.SubElement(root, "network")

    for name, zone in ZONES.items():

        node = ET.SubElement(
            network,
            "zone",
            {"name": name},
        )

        ET.SubElement(node, "subnet").text = zone.subnet
        ET.SubElement(node, "gateway").text = zone.gateway
        ET.SubElement(node, "host_ip").text = zone.host_ip
        ET.SubElement(node, "vmnet").text = zone.vmnet

    rules = ET.SubElement(root, "firewall_rules")

    for rule in firewall.rules:

        node = ET.SubElement(
            rules,
            "rule",
            {"name": rule.name},
        )

        ET.SubElement(node, "source").text = rule.source
        ET.SubElement(node, "destination").text = rule.destination
        ET.SubElement(node, "protocol").text = rule.protocol

        ET.SubElement(node, "port").text = (
            str(rule.port)
            if rule.port is not None
            else "ANY"
        )

        ET.SubElement(node, "action").text = rule.action

    ET.indent(root, space="    ")

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
