import json
import tomllib
from pathlib import Path

import pytest
from homeassistant import components

ROOT = Path(__file__).parent.parent
MANIFEST = ROOT / "custom_components" / "homekit_secure_video" / "manifest.json"


def _development_requirements():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return pyproject["dependency-groups"]["dev"]


def test_home_assistant_version_is_the_same_everywhere():
    minimum = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))[
        "homeassistant"
    ]
    development = _development_requirements()
    assert f"homeassistant=={minimum}" in development
    assert f"pytest-homeassistant[bluetooth]=={minimum}" in development


@pytest.mark.parametrize(
    ("integration", "library"),
    [
        ("camera", "PyTurboJPEG"),
        ("ffmpeg", "ha-ffmpeg"),
        ("homekit", "HAP-python"),
    ],
)
def test_the_libraries_of_core_are_the_ones_home_assistant_pins(integration, library):
    manifest = Path(components.__path__[0]) / integration / "manifest.json"
    [pinned] = [
        requirement.lower()
        for requirement in json.loads(manifest.read_text(encoding="utf-8"))[
            "requirements"
        ]
        if requirement.startswith(library)
    ]
    development = {
        requirement.lower().replace("[qrcode]", "")
        for requirement in _development_requirements()
    }
    assert pinned in development


def test_the_suite_runs_on_the_libraries_of_the_manifest():
    """A library core also pins has a floor, so Home Assistant can move it."""
    hap_python, png = json.loads(MANIFEST.read_text(encoding="utf-8"))["requirements"]
    development = _development_requirements()
    assert hap_python.startswith("HAP-python[QRCode]>=")
    assert hap_python.replace(">=", "==") in development
    assert png.startswith("pypng==")
    assert png in development
