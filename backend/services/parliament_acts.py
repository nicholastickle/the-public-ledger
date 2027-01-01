"""Detect bills enacted under the Parliament Acts 1911 and 1949.

The Bills API has no dedicated Parliament Acts flag, certificate field, or
Royal Assent wording. Across 700 Acts currently in the API, no stage or
publication mentions the Parliament Acts. Historical cases (Hunting Act 2004,
War Crimes Act 1991, and earlier) are not in the Bills API at all.

Signals, in order:
1. Stage, publication, or summary text that mentions the Parliament Acts,
   and only once the bill is an Act.
2. Heuristic: a Commons-starting public Act with Royal Assent, at least one
   Lords stage, and no Lords committee, report, or third reading. That is
   the footprint of Royal Assent without Lords agreement.

The heuristic is conservative. Finance, supply, and appropriation bills are
excluded: older records in the API omit Lords third reading even when the
bill was not enacted under the Parliament Acts. A Lords committee or report
stage means the Lords did consider the bill, so a missing third reading is
treated as an API gap rather than a Parliament Acts enactment.
"""
from __future__ import annotations

_MONEY_OR_SUPPLY_MARKERS = (
    "finance act",
    "finance bill",
    "supply and appropriation",
    "consolidated fund",
)


def _house_name(value: object) -> str | None:
    if isinstance(value, dict):
        return value.get("name")
    return value  # type: ignore[return-value]


def _text_mentions_parliament_acts(*parts: object) -> bool:
    blob = " ".join(str(part or "") for part in parts).lower()
    return "parliament acts" in blob or "parliament act 1911" in blob or "parliament act 1949" in blob


def _is_money_or_supply(bill: dict) -> bool:
    title = f"{bill.get('shortTitle') or ''} {bill.get('longTitle') or ''}".lower()
    return any(marker in title for marker in _MONEY_OR_SUPPLY_MARKERS)


def detect_parliament_acts(
    bill: dict,
    stages: list[dict],
    publications: list[dict] | None = None,
) -> tuple[bool, str | None]:
    texts: list[object] = [
        bill.get("summary"),
        bill.get("longTitle"),
        bill.get("shortTitle"),
        (bill.get("currentStage") or {}).get("description"),
    ]
    for stage in stages:
        texts.append(stage.get("description"))
        texts.append(stage.get("abbreviation"))
    for pub in publications or []:
        texts.append(pub.get("title"))
        pub_type = pub.get("publicationType") or {}
        if isinstance(pub_type, dict):
            texts.append(pub_type.get("name"))
            texts.append(pub_type.get("description"))

    if bill.get("isAct") and _text_mentions_parliament_acts(*texts):
        return True, "api_text"

    if not bill.get("isAct"):
        return False, None

    origin = _house_name(bill.get("originatingHouse"))
    if origin != "Commons":
        return False, None

    # Private Acts follow a different passage and are outside the Parliament Acts.
    if bill.get("billTypeId") == 6:
        return False, None

    if _is_money_or_supply(bill):
        return False, None

    has_royal_assent = False
    lords_stages = 0
    lords_progressed = False
    for stage in stages:
        name = (stage.get("description") or "").lower()
        house = _house_name(stage.get("house"))
        if "royal assent" in name:
            has_royal_assent = True
        if house != "Lords":
            continue
        lords_stages += 1
        if any(
            token in name
            for token in ("committee", "report", "3rd reading", "third reading")
        ):
            lords_progressed = True

    if has_royal_assent and lords_stages and not lords_progressed:
        return True, "heuristic_lords_did_not_complete"
    return False, None
