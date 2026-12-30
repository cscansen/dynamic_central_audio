"""Checks on the config/options flow UI strings — pure JSON, no HA required."""
import json
import os

import pytest

BASE = os.path.join(os.path.dirname(__file__), "..", "custom_components", "dynamic_central_audio")
FILES = ["strings.json", os.path.join("translations", "en.json")]

# (section, step) pairs that show the reference_entity field.
REF_STEPS = [("config", "system"), ("options", "init")]


def _load(rel):
    with open(os.path.join(BASE, rel), encoding="utf-8") as f:
        return json.load(f)


def test_en_translation_matches_strings():
    assert _load(FILES[0]) == _load(FILES[1])


@pytest.mark.parametrize("rel", FILES)
@pytest.mark.parametrize("section,step", REF_STEPS)
def test_reference_entity_label_and_description(rel, section, step):
    s = _load(rel)[section]["step"][step]
    label = s["data"]["reference_entity"]
    assert label == "Any zone media player"
    assert "reference" not in label.lower()
    desc = s["data_description"]["reference_entity"]
    assert "any zone" in desc.lower()
    assert "source_list" in desc
