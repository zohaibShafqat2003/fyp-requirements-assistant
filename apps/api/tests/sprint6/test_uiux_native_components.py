from __future__ import annotations

from maf.agents.uiux_agent import build_uiux_pack


def _sample_story() -> dict:
    return {
        "id": "story_rx_1",
        "title": "Pharmacist Dispenses Medication Safely",
        "journey": "prescription_management",
        "persona": "Pharmacist",
        "objective": "Dispense medication after prescription and stock checks.",
        "story": "As a Pharmacist, I want to dispense medications accurately, so that patient safety is ensured.",
        "flow": [
            "Open prescription queue.",
            "Check stock availability.",
            "Confirm dispense action.",
        ],
        "ac": [
            "System validates prescription against stock and dosage.",
            "Dispense event is audited with actor and timestamp.",
        ],
    }


def test_native_components_are_not_generic_only():
    pack = build_uiux_pack(
        stories=[_sample_story()],
        context_pack={"key_personas": ["Pharmacist"], "domain": "hospital"},
        domain_pack={"domain": "hospital"},
    )
    screens = list(pack.get("screens") or [])
    assert screens
    generic = {"Header", "Content", "Primary Action"}
    for sc in screens:
        comps = set(sc.get("components") or [])
        assert comps
        assert not comps.issubset(generic)


def test_native_states_include_sprint6_required_states():
    pack = build_uiux_pack(
        stories=[_sample_story()],
        context_pack={"key_personas": ["Pharmacist"], "domain": "hospital"},
        domain_pack={"domain": "hospital"},
    )
    screens = list(pack.get("screens") or [])
    assert screens
    required_states = {
        "loading",
        "empty",
        "error",
        "success",
        "validation_error",
        "permission_denied",
    }
    for sc in screens:
        states = set((sc.get("states") or {}).keys())
        assert required_states.issubset(states)
