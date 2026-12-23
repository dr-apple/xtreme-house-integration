import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture(name="mock_bluetooth_adapters")
def _no_bluetooth():
    """Wird hier nicht gebraucht, die mitgelieferte Nachbildung läuft nur unter Linux."""
    yield


@pytest.fixture
def expected_lingering_timers():
    """MQTT lässt nach dem Test einen eigenen Zeitgeber stehen."""
    return True
