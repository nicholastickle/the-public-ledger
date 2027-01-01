#!/usr/bin/env python3
"""Compare a Public Ledger backend against the live Parliament APIs.

Usage (from backend/):
  python scripts/compare_parliament.py --backend http://127.0.0.1:8000
  python scripts/compare_parliament.py --backend https://the-public-ledger-api.fly.dev

Read-only: public GETs only. Prints mismatch counts for bills, stages, and
live statutory instruments.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date


BILLS_API = "https://bills-api.parliament.uk/api/v1"
SI_API = "https://statutoryinstruments-api.parliament.uk/api/v2"
WHATSON = "https://whatson-api.parliament.uk/calendar/sessions/fordate.json/{day}"


def get_json(url: str) -> object:
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def paged_backend(base: str, path: str, extra: dict | None = None) -> list[dict]:
    rows: list[dict] = []
    skip = 0
    take = 100
    while True:
        params = {"skip": skip, "take": take}
        if extra:
            params.update(extra)
        url = f"{base.rstrip('/')}{path}?{urllib.parse.urlencode(params)}"
        chunk = get_json(url)
        if not isinstance(chunk, list) or not chunk:
            break
        rows.extend(chunk)
        if len(chunk) < take:
            break
        skip += take
    return rows


def current_session_id() -> int:
    payload = get_json(WHATSON.format(day=date.today().isoformat()))
    return int(payload["SessionId"])


def session_bills(session_id: int) -> list[dict]:
    bills: list[dict] = []
    skip = 0
    take = 50
    while True:
        url = (
            f"{BILLS_API}/Bills?Session={session_id}&Skip={skip}&Take={take}"
            "&SortOrder=DateUpdatedDescending"
        )
        payload = get_json(url)
        items = payload.get("items") or []
        bills.extend(items)
        skip += take
        if not items or skip >= payload.get("totalResults", 0):
            break
    return bills


def bill_stages(bill_id: int) -> list[dict]:
    stages: list[dict] = []
    skip = 0
    take = 50
    while True:
        payload = get_json(f"{BILLS_API}/Bills/{bill_id}/Stages?Skip={skip}&Take={take}")
        items = payload.get("items") or []
        stages.extend(items)
        skip += take
        if not items or skip >= payload.get("totalResults", 0):
            break
    return stages


def live_statutory_instruments() -> list[dict]:
    items: list[dict] = []
    skip = 0
    take = 50
    while True:
        payload = get_json(
            f"{SI_API}/StatutoryInstrument?ParliamentaryProcessConcluded=false"
            f"&Skip={skip}&Take={take}"
        )
        page = payload.get("items") or []
        items.extend(page)
        skip += take
        if not page or skip >= payload.get("totalResults", 0):
            break
    return items


def house_name(value: object) -> str | None:
    if isinstance(value, dict):
        return value.get("name")
    return value  # type: ignore[return-value]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    backend = args.backend.rstrip("/")

    session_id = current_session_id()
    parliament_bills = session_bills(session_id)
    parliament_ids = {b["billId"] for b in parliament_bills}

    backend_by_status: dict[str, list[dict]] = {}
    backend_ids: set[int] = set()
    for status in ("active", "completed", "defeated", "withdrawn"):
        rows = paged_backend(backend, "/api/v1/bills", {"status": status})
        backend_by_status[status] = rows
        backend_ids.update(row["id"] for row in rows)

    missing = sorted(parliament_ids - backend_ids)
    extra_active = [
        row["id"]
        for row in backend_by_status["active"]
        if row["id"] not in parliament_ids
    ]

    print(f"Current session: {session_id}")
    print(f"Parliament session bills: {len(parliament_ids)}")
    print(
        "Backend bills: "
        f"active={len(backend_by_status['active'])} "
        f"completed={len(backend_by_status['completed'])} "
        f"defeated={len(backend_by_status['defeated'])} "
        f"withdrawn={len(backend_by_status['withdrawn'])} "
        f"unique={len(backend_ids)}"
    )
    print(f"Session bills missing from backend: {len(missing)} {missing[:20]}")
    print(f"Backend active bills not in current session: {len(extra_active)}")

    stage_mismatches = 0
    status_mismatches = 0
    stage_examples: list[str] = []
    status_examples: list[str] = []
    compared = 0
    parliament_by_id = {b["billId"]: b for b in parliament_bills}

    for bill_id in sorted(parliament_ids & backend_ids):
        compared += 1
        try:
            backend_bill = get_json(f"{backend}/api/v1/bills/{bill_id}")
            backend_stages = get_json(f"{backend}/api/v1/bills/{bill_id}/stages")
        except urllib.error.HTTPError as exc:
            status_mismatches += 1
            status_examples.append(f"{bill_id}: backend HTTP {exc.code}")
            continue
        api_bill = parliament_by_id[bill_id]
        api_stages = bill_stages(bill_id)
        api_stage_ids = [s.get("id") for s in api_stages]
        backend_stage_ids = [s.get("id") for s in backend_stages]
        if api_stage_ids != backend_stage_ids:
            stage_mismatches += 1
            if len(stage_examples) < 15:
                stage_examples.append(
                    f"{bill_id} {api_bill.get('shortTitle')}: "
                    f"API {len(api_stage_ids)} stages vs backend {len(backend_stage_ids)}"
                )
        api_current = (api_bill.get("currentStage") or {}).get("description")
        if (
            backend_bill.get("current_stage_name") != api_current
            or bool(backend_bill.get("is_act")) != bool(api_bill.get("isAct"))
            or bool(backend_bill.get("is_defeated")) != bool(api_bill.get("isDefeated"))
        ):
            status_mismatches += 1
            if len(status_examples) < 15:
                status_examples.append(
                    f"{bill_id} {api_bill.get('shortTitle')}: "
                    f"backend stage={backend_bill.get('current_stage_name')!r} "
                    f"act={backend_bill.get('is_act')} "
                    f"API stage={api_current!r} act={api_bill.get('isAct')}"
                )

        # Stage name / house / order for overlapping IDs
        backend_stage_map = {s.get("id"): s for s in backend_stages}
        for stage in api_stages:
            other = backend_stage_map.get(stage.get("id"))
            if other is None:
                continue
            if (
                other.get("stage_name") != stage.get("description")
                or other.get("house") != house_name(stage.get("house"))
                or other.get("sort_order") != stage.get("sortOrder")
            ):
                stage_mismatches += 1
                if len(stage_examples) < 15:
                    stage_examples.append(
                        f"{bill_id} stage {stage.get('id')}: field mismatch"
                    )
                break

    print(f"Compared {compared} overlapping session bills")
    print(f"Stage mismatches: {stage_mismatches}")
    for line in stage_examples:
        print(f"  {line}")
    print(f"Current-stage/status mismatches: {status_mismatches}")
    for line in status_examples:
        print(f"  {line}")

    live = live_statutory_instruments()
    live_ids = {(item.get("value") or {}).get("id") for item in live}
    live_ids.discard(None)
    backend_regs = paged_backend(backend, "/api/v1/regulations")
    backend_pending = paged_backend(backend, "/api/v1/regulations", {"status": "pending"})
    backend_reg_ids = {row["id"] for row in backend_regs}
    missing_live = sorted(live_ids - backend_reg_ids)
    print(f"Parliament live SIs (process not concluded): {len(live_ids)}")
    print(f"Backend regulations listed: {len(backend_reg_ids)}")
    print(f"Backend pending/live regulations: {len(backend_pending)}")
    print(f"Live SIs missing from backend: {len(missing_live)} {missing_live[:10]}")
    print("Live SI procedures:", dict(Counter(
        ((item.get("value") or {}).get("procedure") or {}).get("name") for item in live
    )))

    problems = (
        len(missing)
        + len(extra_active)
        + stage_mismatches
        + status_mismatches
        + len(missing_live)
    )
    print(f"Total problem count: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
