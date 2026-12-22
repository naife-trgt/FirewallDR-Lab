import pytest

from simulation.core.backup_engine import BackupEngine
from simulation.core.firewall_engine import FirewallEngine
from simulation.core.recovery_engine import RecoveryEngine


@pytest.fixture
def password():
    return "synthetic-test-passphrase-123"


@pytest.fixture
def engine(tmp_path):
    return BackupEngine(tmp_path / "archive")


@pytest.fixture
def recovery(engine):
    return RecoveryEngine(FirewallEngine(), engine)

