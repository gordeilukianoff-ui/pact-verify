import pytest

from pact_verify import verify_panel

DOC = """Settlement X USD
Item CURRENT PREVIOUS
Gross sales 1512.94 3532.75
Total fees 23.43 30.65
Refunds 52.33 54.12
Net payable 1437.18 3447.98"""
VOTES = {"a": "$1,437.18", "b": "1437.18", "c": " 1437.18 ", "d": None}


def test_roster():
    r = verify_panel(DOC, VOTES)
    assert r.result.reason == "no_quorum" and r.candidate_cents is None
    assert (r.size, r.required, r.votes, r.abstained) == (4, 4, 3, 1)
    r = verify_panel(DOC, VOTES, required=3)
    assert r.result.decision == "accept"
    assert r.to_dict()["result"]["evidence"]["current_cents"] == 143718


@pytest.mark.parametrize("bad", [True, 2, 5, 3.0, 0, -1])
def test_threshold(bad):
    with pytest.raises(ValueError):
        verify_panel(DOC, VOTES, required=bad)


@pytest.mark.parametrize(
    "voters", [{}, {"a": None}, {"a": None, " A ": None}, {" ": None, "b": None}]
)
def test_invalid_roster(voters):
    with pytest.raises(ValueError):
        verify_panel(DOC, voters)


@pytest.mark.parametrize(
    "value",
    ["?", "1437.180", "1,43,7.18", "1437.18 USD", 1437.18, " " * 80 + "1437.18"],
)
def test_abstentions(value):
    assert verify_panel(DOC, dict.fromkeys(VOTES, value)).abstained == 4


def test_shared_error():
    bad = DOC.replace("1437.18", "1437.28")
    r = verify_panel(bad, dict.fromkeys(VOTES, "1437.28"))
    assert r.votes == 4 and r.result.reason == "arithmetic_mismatch"
    assert (
        verify_panel(DOC, dict.fromkeys(VOTES, "3447.98")).result.reason
        == "period_mismatch"
    )
    assert verify_panel("", VOTES, required=3).result.reason == "invalid_document"
