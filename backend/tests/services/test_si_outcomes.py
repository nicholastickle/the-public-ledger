from services.si_outcomes import derive_outcome, derive_prayer_status, derive_sifting


def test_approved_affirmative_outcome() -> None:
    result = derive_outcome(
        {"procedure": {"name": "Draft affirmative"}},
        [
            {"steps": ["Motion to approve the instrument tabled by the Government"], "itemDate": "2026-01-01"},
            {"steps": ["Instrument approved"], "itemDate": "2026-02-01"},
            {"steps": ["Instrument made (signed into law)"], "itemDate": "2026-02-02"},
            {"steps": ["Procedure concluded in the House of Commons and the House of Lords"], "itemDate": "2026-02-02"},
        ],
    )
    assert result["outcome"] == "approved"
    assert result["outcome_date"] == "2026-02-01"
    assert result["process_concluded_at"] == "2026-02-02"


def test_withdrawn_affirmative_is_not_treated_as_annulled() -> None:
    result = derive_outcome(
        {"procedure": {"name": "Draft affirmative"}},
        [
            {"steps": ["Instrument withdrawn from the House of Commons"], "itemDate": "2026-12-14"},
            {"steps": ["Instrument cannot become law"], "itemDate": "2026-12-14"},
        ],
    )
    assert result["outcome"] == "withdrawn"


def test_fatal_prayer_tabled_then_instrument_remains_law() -> None:
    items = [
        {"steps": ["Motion (prayer) to stop the instrument being law tabled"], "itemDate": "2026-11-25"},
        {"steps": ["Objection period ends"], "itemDate": "2026-12-07"},
        {"steps": ["Instrument remains law"], "itemDate": "2026-12-07"},
        {"steps": ["Instrument comes into force as law"], "itemDate": "2026-11-26"},
    ]
    assert derive_prayer_status(items) == "tabled"
    result = derive_outcome({"procedure": {"name": "Made negative"}, "paperMadeDate": "2026-10-28"}, items)
    assert result["outcome"] == "made"
    assert result["prayer_status"] == "tabled"
    assert result["came_into_force"] is True


def test_nonfatal_prayer_rejected() -> None:
    items = [
        {"steps": ["Non-fatal motion (prayer) to object to the instrument tabled"], "itemDate": "2026-03-01"},
        {"steps": ["Chamber debate"], "itemDate": "2026-03-10"},
        {"steps": ["Question on non-fatal motion (prayer) to object to the instrument put"], "itemDate": "2026-03-10"},
        {"steps": ["Non-fatal motion (prayer) to object to the instrument rejected"], "itemDate": "2026-03-10"},
        {"steps": ["Instrument remains law"], "itemDate": "2026-04-01"},
    ]
    assert derive_prayer_status(items) == "rejected"
    result = derive_outcome({"procedure": {"name": "Made negative"}}, items)
    assert result["outcome"] == "made"
    assert result["prayer_status"] == "rejected"


def test_fatal_stop_motion_rejected_without_the_word_prayer() -> None:
    items = [
        {"steps": ["Motion to stop the instrument becoming law tabled"], "itemDate": "2018-12-12"},
        {"steps": ["Chamber debate"], "itemDate": "2018-12-18"},
        {
            "steps": [
                "Question on motion to stop the instrument becoming law put",
                "Motion to stop the instrument becoming law rejected",
            ],
            "itemDate": "2018-12-18",
        },
        {"steps": ["Instrument approved"], "itemDate": "2018-12-18"},
    ]
    assert derive_prayer_status(items) == "rejected"
    result = derive_outcome({"procedure": {"name": "Draft affirmative"}}, items)
    assert result["outcome"] == "approved"
    assert result["prayer_status"] == "rejected"


def test_fatal_prayer_success_annuls_negative_instrument() -> None:
    items = [
        {"steps": ["Motion (prayer) to stop the instrument being law tabled"], "itemDate": "2026-03-01"},
        {"steps": ["Instrument cannot become law"], "itemDate": "2026-03-20"},
    ]
    result = derive_outcome({"procedure": {"name": "Made negative"}}, items)
    assert result["prayer_status"] == "succeeded"
    assert result["outcome"] == "annulled"


def test_lapsed_and_revoked_outcomes() -> None:
    lapsed = derive_outcome(
        {"procedure": {"name": "Draft affirmative"}},
        [{"steps": ["Motion to approve the instrument lapsed at end of session"], "itemDate": "2026-05-01"}],
    )
    revoked = derive_outcome(
        {"procedure": {"name": "Made negative"}},
        [{"steps": ["Instrument replaced by revoking instrument"], "itemDate": "2026-05-02"}],
    )
    assert lapsed["outcome"] == "lapsed"
    assert revoked["outcome"] == "revoked"


def test_sifting_recommendation_and_relaying_link() -> None:
    detail = {
        "procedure": {"name": "Proposed negative statutory instrument"},
        "followedByInstrument": {"id": "TlDkHe4Y", "name": "Aviation Safety (Amendment) Regulations 2026"},
    }
    items = [
        {"steps": ["Committee sifting period ends"], "itemDate": "2026-02-10"},
        {
            "steps": [
                "Secondary Legislation Scrutiny Committee (SLSC) recommended the instrument should follow the affirmative procedure"
            ],
            "itemDate": "2026-02-03",
        },
        {"steps": ["Procedure concluded in the House of Commons and the House of Lords"], "itemDate": "2026-02-04"},
    ]
    sifting = derive_sifting(detail, items)
    assert sifting["sifting_result"] == "affirmative_recommended"
    assert sifting["sifting_deadline"] == "2026-02-10"
    assert sifting["followed_by_instrument_id"] == "TlDkHe4Y"
    assert sifting["recommended_for_procedure_change"] is True
    result = derive_outcome(detail, items)
    assert result["outcome"] != "approved"


def test_sifting_agreed_negative_links_the_relaid_instrument() -> None:
    detail = {
        "procedure": {"name": "Proposed negative statutory instrument"},
        "followedByInstrument": {"id": "X9tvAYCz"},
    }
    items = [
        {
            "steps": [
                "Secondary Legislation Scrutiny Committee (SLSC) agreed the instrument should follow the negative procedure"
            ],
            "itemDate": "2026-04-28",
        },
        {"steps": ["Committee sifting period ends"], "itemDate": "2026-05-19"},
    ]
    sifting = derive_sifting(detail, items)
    assert sifting["sifting_result"] == "negative_agreed"
    assert sifting["recommended_for_procedure_change"] is False
    assert sifting["followed_by_instrument_id"] == "X9tvAYCz"
