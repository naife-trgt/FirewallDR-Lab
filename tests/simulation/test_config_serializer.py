import xml.etree.ElementTree as ET

from simulation.core.config_serializer import serialize_configuration
from simulation.core.network_config import DEFAULT_RULES, ZONES


def test_xml_represents_network_and_rules(recovery):
    xml = serialize_configuration(recovery.firewall)
    assert xml.startswith(b"<?xml")
    root = ET.fromstring(xml)
    assert root.attrib == {"schema_version": "1", "environment": "simulation"}
    for zone in root.findall("network/zone"):
        baseline = ZONES[zone.attrib["name"]]
        assert zone.findtext("subnet") == baseline.subnet
        assert zone.findtext("gateway") == baseline.gateway
    assert [node.attrib["name"] for node in root.findall("firewall_rules/rule")] == [
        rule.name for rule in DEFAULT_RULES
    ]
    assert root.findtext("firewall_rules/rule[2]/port") == "ANY"

