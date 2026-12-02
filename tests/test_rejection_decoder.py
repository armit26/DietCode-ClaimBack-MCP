import pytest
from fastapi.testclient import TestClient

from mcp_server.rejection_decoder import PRESETS, decode_rejection, _format_inr

PRESET = {p["id"]: p["text"] for p in PRESETS}


def _categories(result, violation=True):
    return {e["category"] for e in result["detected_excuses"] if e["violation"] == violation}


def _rule_ids(result):
    return {c["rule_id"] for c in result["irdai_citations"]}


def test_three_presets_exist():
    assert [p["id"] for p in PRESETS] == ["moratorium_ped", "room_rent_cut", "stall_45_day"]


def test_format_inr_indian_grouping():
    assert _format_inr(35550) == "35,550"
    assert _format_inr(173140) == "1,73,140"
    assert _format_inr(500) == "500"


# --- Preset 1: Moratorium / PED ------------------------------------------
def test_moratorium_preset_flags_violation_after_60_months():
    res = decode_rejection(PRESET["moratorium_ped"], continuous_coverage_months=72)
    assert "Moratorium / PED non-disclosure" in _categories(res)
    assert "IRDAI_MORATORIUM_60M" in _rule_ids(res)
    assert "72 months" in res["rebuttal_paragraph"]
    assert "established fraud" in res["rebuttal_paragraph"]
    assert any("pre-existing" in e["sentence"].lower() for e in res["detected_excuses"])


def test_moratorium_not_a_violation_under_60_months():
    res = decode_rejection(PRESET["moratorium_ped"], continuous_coverage_months=30)
    assert _categories(res) == set()
    assert res["rebuttal_paragraph"] == ""
    assert "IRDAI_MORATORIUM_60M" not in _rule_ids(res)


def test_moratorium_unknown_months_is_not_asserted_as_violation():
    res = decode_rejection(PRESET["moratorium_ped"])
    assert _categories(res) == set()
    assert "not supplied" in res["detected_excuses"][0]["note"]


def test_moratorium_with_fraud_allegation_demands_proof_not_claims_win():
    text = PRESET["moratorium_ped"] + " This is also a case of fraud."
    res = decode_rejection(text, continuous_coverage_months=72)
    assert _categories(res) == set()  # fraud exception: not flagged as a clear violation
    assert "established" in res["rebuttal_paragraph"]


# --- Preset 2: Room-rent --------------------------------------------------
def test_room_rent_preset_flags_blanket_deduction():
    res = decode_rejection(PRESET["room_rent_cut"])
    assert "Proportionate room-rent deduction" in _categories(res)
    assert "IRDAI_PMC_CRC_REPUDIATION" in _rule_ids(res)
    assert "pharmacy" in res["rebuttal_paragraph"]


def test_room_rent_limit_without_blanket_scope_not_flagged():
    res = decode_rejection("Your room rent limit was exceeded. Room rent limit applies.")
    assert _categories(res) == set()
    assert res["rebuttal_paragraph"] == ""


# --- Preset 3: 45-day stall ----------------------------------------------
def test_stall_preset_flags_15_day_breach_with_duplicate_proof():
    res = decode_rejection(PRESET["stall_45_day"], duplicate_overcharge_inr=35550)
    assert "45-day investigation stall" in _categories(res)
    assert "IRDAI_REIMBURSEMENT_15D" in _rule_ids(res)
    assert "15 days" in res["rebuttal_paragraph"]
    assert "Bank rate + 2%" in res["rebuttal_paragraph"]
    assert "RapidFuzz" in res["rebuttal_paragraph"]
    assert "35,550" in res["rebuttal_paragraph"]


def test_stall_without_duplicates_omits_rapidfuzz_claim():
    res = decode_rejection(PRESET["stall_45_day"])
    assert "RapidFuzz" not in res["rebuttal_paragraph"]


# --- Misc -----------------------------------------------------------------
def test_citations_come_from_rules_file():
    res = decode_rejection(PRESET["stall_45_day"])
    cite = next(c for c in res["irdai_citations"] if c["rule_id"] == "IRDAI_REIMBURSEMENT_15D")
    assert "V.2(ii)" in cite["citation"]


def test_unrelated_letter_matches_nothing():
    res = decode_rejection("Thank you for your claim. It has been approved in full.")
    assert res["detected_excuses"] == []
    assert res["rebuttal_paragraph"] == ""
    assert res["violation_count"] == 0


def test_empty_text_raises():
    with pytest.raises(ValueError):
        decode_rejection("   ")


# --- API ------------------------------------------------------------------
@pytest.fixture(scope="module")
def client():
    from api import app

    return TestClient(app)


def test_api_presets(client):
    r = client.get("/api/rejection-decoder/presets")
    assert r.status_code == 200
    presets = r.json()["presets"]
    assert len(presets) == 3
    assert all(p["id"] and p["label"] and p["text"] for p in presets)


@pytest.mark.parametrize(
    "preset_id,expected_rule",
    [
        ("moratorium_ped", "IRDAI_MORATORIUM_60M"),
        ("room_rent_cut", "IRDAI_PMC_CRC_REPUDIATION"),
        ("stall_45_day", "IRDAI_REIMBURSEMENT_15D"),
    ],
)
def test_api_decodes_each_preset(client, preset_id, expected_rule):
    r = client.post(
        "/api/rejection-decoder",
        json={
            "rejection_text": PRESET[preset_id],
            "continuous_coverage_months": 72,
            "duplicate_overcharge_inr": 35550,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["violation_count"] >= 1
    assert body["rebuttal_paragraph"]
    assert expected_rule in {c["rule_id"] for c in body["irdai_citations"]}
    assert body["detected_excuses"][0]["sentence"]


def test_api_rejects_empty_text(client):
    r = client.post("/api/rejection-decoder", json={"rejection_text": ""})
    assert r.status_code == 422


def test_api_rejects_negative_months(client):
    r = client.post(
        "/api/rejection-decoder",
        json={"rejection_text": "x", "continuous_coverage_months": -1},
    )
    assert r.status_code == 422
