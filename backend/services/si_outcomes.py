"""Derive statutory-instrument outcomes and sifting results from SI API data.

Business-item step strings are the primary signal. They are explicit
parliamentary events rather than inferred from dates. Prayer motions are
split into fatal prayers (annulment) and non-fatal objection motions.
"""
from __future__ import annotations

from datetime import datetime


def _steps(business_items: list[dict]) -> list[tuple[str, str | None]]:
    rows: list[tuple[str, str | None]] = []
    for item in business_items:
        date = item.get("itemDate")
        for step in item.get("steps") or []:
            rows.append((step, date))
    return rows


def _latest(steps: list[tuple[str, str | None]], *needles: str) -> str | None:
    found = None
    for step, date in steps:
        lowered = step.lower()
        if any(needle in lowered for needle in needles):
            found = date
    return found


def _has(steps: list[tuple[str, str | None]], *needles: str) -> bool:
    return any(any(needle in step.lower() for needle in needles) for step, _ in steps)


def _procedure_name(detail: dict) -> str:
    return ((detail.get("procedure") or {}).get("name") or "").lower()


def _is_negative(detail: dict) -> bool:
    name = _procedure_name(detail)
    return "negative" in name and "affirmative" not in name


def _is_affirmative(detail: dict) -> bool:
    return "affirmative" in _procedure_name(detail)


def _fatal_prayer(steps: list[tuple[str, str | None]]) -> bool:
    return _has(
        steps,
        "prayer) to stop",
        "prayer to stop the instrument",
        "motion to stop the instrument becoming law",
        "motion to stop the instrument being law",
    )


def _nonfatal_prayer(steps: list[tuple[str, str | None]]) -> bool:
    return _has(
        steps,
        "non-fatal motion (prayer)",
        "non-fatal motion to object",
    )


def derive_prayer_status(business_items: list[dict]) -> str | None:
    steps = _steps(business_items)
    fatal = _fatal_prayer(steps)
    nonfatal = _nonfatal_prayer(steps)
    if not fatal and not nonfatal:
        return None

    if fatal and _has(steps, "cannot become law"):
        return "succeeded"
    if _has(
        steps,
        "prayer) to stop the instrument being law approved",
        "motion to stop the instrument becoming law approved",
        "motion to stop the instrument being law approved",
    ):
        return "succeeded"
    if fatal and _has(
        steps,
        "motion to stop the instrument becoming law rejected",
        "motion to stop the instrument being law rejected",
        "prayer) to stop the instrument being law rejected",
    ):
        return "rejected"
    if nonfatal and _has(steps, "non-fatal motion (prayer) to object to the instrument rejected"):
        return "rejected"
    if nonfatal and _has(steps, "non-fatal motion to object to the instrument rejected"):
        return "rejected"
    if _has(steps, "prayer") and _has(steps, "withdrawn") and not _has(steps, "remains law"):
        if _has(steps, "rejected"):
            return "rejected"
        return "withdrawn"
    if _has(steps, "chamber debate", "delegated legislation committee") and (
        fatal or nonfatal
    ):
        if _has(steps, "rejected"):
            return "rejected"
        return "debated"
    if _has(steps, "question on") and (fatal or nonfatal):
        if _has(steps, "rejected"):
            return "rejected"
        return "debated"
    return "tabled"


def derive_sifting(detail: dict, business_items: list[dict]) -> dict:
    steps = _steps(business_items)
    procedure = _procedure_name(detail)
    is_proposed = "proposed negative" in procedure
    recommended = _has(steps, "should follow the affirmative procedure")
    agreed_negative = _has(steps, "should follow the negative procedure")
    deadline = _latest(steps, "committee sifting period ends")
    if recommended:
        result = "affirmative_recommended"
        recommended_flag: bool | None = True
    elif agreed_negative:
        result = "negative_agreed"
        recommended_flag = False
    elif is_proposed:
        result = "pending"
        recommended_flag = None
    else:
        result = None
        recommended_flag = None
    followed = detail.get("followedByInstrument") or {}
    preceded = detail.get("precededByInstrument") or {}
    return {
        "sifting_result": result,
        "sifting_deadline": deadline,
        "recommended_for_procedure_change": recommended_flag,
        "followed_by_instrument_id": followed.get("id") if isinstance(followed, dict) else None,
        "preceded_by_instrument_id": preceded.get("id") if isinstance(preceded, dict) else None,
    }


def derive_outcome(detail: dict, business_items: list[dict]) -> dict:
    steps = _steps(business_items)
    prayer = derive_prayer_status(business_items)
    came_into_force = _has(steps, "comes into force", "remains law")
    concluded_at = _latest(steps, "procedure concluded")

    outcome = "pending"
    outcome_date = None

    withdrawn = _has(
        steps,
        "instrument withdrawn",
        "proposed negative statutory instrument withdrawn",
    )
    if withdrawn:
        outcome = "withdrawn"
        outcome_date = _latest(
            steps,
            "instrument withdrawn",
            "proposed negative statutory instrument withdrawn",
        )
    elif _has(steps, "replaced by revoking"):
        outcome = "revoked"
        outcome_date = _latest(steps, "replaced by revoking")
    elif prayer == "succeeded" or (
        _is_negative(detail) and _fatal_prayer(steps) and _has(steps, "cannot become law")
    ):
        outcome = "annulled"
        outcome_date = _latest(steps, "cannot become law", "prayer")
    elif _has(steps, "instrument approved"):
        outcome = "approved"
        outcome_date = _latest(steps, "instrument approved")
    elif _has(steps, "lapsed at end of session"):
        outcome = "lapsed"
        outcome_date = _latest(steps, "lapsed at end of session")
    elif _is_affirmative(detail) and _has(steps, "cannot become law") and not _has(
        steps, "instrument approved"
    ):
        outcome = "not_approved"
        outcome_date = _latest(steps, "cannot become law")
    elif _has(steps, "instrument remains law", "objection period ends"):
        outcome = "made"
        outcome_date = _latest(steps, "remains law", "objection period ends")
    elif detail.get("paperMadeDate") and not concluded_at:
        outcome = "pending"
        outcome_date = detail.get("paperMadeDate")
    elif concluded_at and detail.get("paperMadeDate"):
        outcome = "made"
        outcome_date = concluded_at

    if came_into_force and outcome == "pending" and concluded_at:
        outcome = "made"
        outcome_date = outcome_date or concluded_at

    sifting = derive_sifting(detail, business_items)
    return {
        "outcome": outcome,
        "outcome_date": outcome_date,
        "prayer_status": prayer,
        "came_into_force": came_into_force,
        "process_concluded_at": concluded_at,
        **sifting,
    }


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
