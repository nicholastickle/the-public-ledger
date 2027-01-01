from services.parliament_acts import detect_parliament_acts


def test_detects_parliament_acts_from_publication_text() -> None:
    flagged, signal = detect_parliament_acts(
        {"isAct": True, "originatingHouse": "Commons", "billTypeId": 1},
        [{"description": "Royal Assent", "house": "Unassigned"}],
        [{"title": "Passed in accordance with the Parliament Acts 1911 and 1949"}],
    )
    assert flagged is True
    assert signal == "api_text"


def test_heuristic_flags_commons_act_when_lords_never_progressed() -> None:
    flagged, signal = detect_parliament_acts(
        {
            "isAct": True,
            "originatingHouse": "Commons",
            "billTypeId": 1,
            "shortTitle": "Example Reform Act",
        },
        [
            {"description": "3rd reading", "house": "Commons"},
            {"description": "1st reading", "house": "Lords"},
            {"description": "2nd reading", "house": "Lords"},
            {"description": "Royal Assent", "house": "Unassigned"},
        ],
    )
    assert flagged is True
    assert signal == "heuristic_lords_did_not_complete"


def test_ordinary_act_with_lords_third_reading_is_not_flagged() -> None:
    flagged, signal = detect_parliament_acts(
        {"isAct": True, "originatingHouse": "Commons", "billTypeId": 1},
        [
            {"description": "3rd reading", "house": "Commons"},
            {"description": "3rd reading", "house": "Lords"},
            {"description": "Royal Assent", "house": "Unassigned"},
        ],
    )
    assert flagged is False
    assert signal is None


def test_lords_report_without_third_reading_is_treated_as_an_api_gap() -> None:
    flagged, _ = detect_parliament_acts(
        {
            "isAct": True,
            "originatingHouse": "Commons",
            "billTypeId": 1,
            "shortTitle": "Local Government Example Act",
        },
        [
            {"description": "1st reading", "house": "Lords"},
            {"description": "2nd reading", "house": "Lords"},
            {"description": "Committee stage", "house": "Lords"},
            {"description": "Report stage", "house": "Lords"},
            {"description": "Royal Assent", "house": "Unassigned"},
        ],
    )
    assert flagged is False


def test_finance_act_missing_lords_third_reading_is_not_flagged() -> None:
    flagged, _ = detect_parliament_acts(
        {
            "isAct": True,
            "originatingHouse": "Commons",
            "billTypeId": 1,
            "shortTitle": "Finance Act 2009",
        },
        [
            {"description": "1st reading", "house": "Lords"},
            {"description": "2nd reading", "house": "Lords"},
            {"description": "Royal Assent", "house": "Unassigned"},
        ],
    )
    assert flagged is False


def test_lords_starting_act_is_not_flagged() -> None:
    flagged, _ = detect_parliament_acts(
        {"isAct": True, "originatingHouse": "Lords", "billTypeId": 1},
        [{"description": "Royal Assent", "house": "Unassigned"}],
    )
    assert flagged is False


def test_accountability_to_parliament_title_is_not_a_parliament_acts_signal() -> None:
    flagged, signal = detect_parliament_acts(
        {
            "isAct": False,
            "shortTitle": "Arm's-Length Bodies (Accountability to Parliament) Bill",
            "originatingHouse": "Commons",
        },
        [{"description": "2nd reading", "house": "Commons"}],
    )
    assert flagged is False
    assert signal is None
