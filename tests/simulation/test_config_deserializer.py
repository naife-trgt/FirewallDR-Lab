import xml.etree.ElementTree as ET

import pytest

from simulation.core.config_deserializer import deserialize_configuration
from simulation.core.config_serializer import serialize_configuration


def test_round_trip_preserves_order(recovery):
    firewall = recovery.firewall
    firewall.rules.reverse()
    assert deserialize_configuration(serialize_configuration(firewall)) == firewall.rules


@pytest.mark.parametrize(("original", "replacement"), [
    (b"<firewalldr ", b"<different "),
    (b'environment="simulation"', b'environment="other"'),
    (b'schema_version="1"', b'schema_version="0"'),
    (b"<network>", b"<network><unknown />"),
    (b"<source>WAN</source>", b"<source>WAN</source><source>LAN</source>"),
    (b"10.10.10.0/24", b"10.10.15.0/24"),
    (b"<port>443</port>", b"<port>1</port>"),
])
def test_reject_unexpected_xml(recovery, original, replacement):
    xml = serialize_configuration(recovery.firewall)
    assert original in xml
    with pytest.raises((ValueError, ET.ParseError)):
        deserialize_configuration(xml.replace(original, replacement, 1))


@pytest.mark.parametrize("xml", [b"", b"<unfinished", b"<!DOCTYPE firewalldr><firewalldr/>"])
def test_reject_invalid_xml(xml):
    with pytest.raises((ValueError, ET.ParseError)):
        deserialize_configuration(xml)

