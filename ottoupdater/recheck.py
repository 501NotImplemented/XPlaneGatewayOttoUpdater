"""ottoupdater check --uploaded: uploads that wait for a moderator, against the rules of today."""
from __future__ import annotations

import os

from . import check, config, gateway, state


def check_one(icao: str) -> tuple[str, bool]:
    """(report, has a problem) of one uploaded airport; an empty report when it is approved."""
    up = state.load(icao)["uploaded"]
    head = f"{icao} #{up.get('scenery_id')}"
    try:
        apt = gateway.airport_or_none(icao) or {}
        row = next((s for s in apt.get("scenery", []) if s["sceneryId"] == up.get("scenery_id")), {})
        status = row.get("Status") or "unknown"
        if status in ("Approved", "Recommended"):
            return "", False
        errors = check.run(icao)["errors"]      # state is not marked: this is only a look
    except (Exception, SystemExit) as e:        # one broken folder or a 503 must not end the sweep
        return f"{head}: could not be checked: {e}", True
    note = "" if up.get("content_hash") == state.content_hash(icao) else " (work/ changed since the upload)"
    return "\n".join([f"{head} {status}: {len(errors)} error(s){note}", *(f"   ERROR {e}" for e in errors)]), bool(errors)


def run() -> int:
    """Today's rules over our submissions that still wait for a moderator (or were declined).

    Rules keep being added after an upload: XUK006B #113410 (2026-12-07) failed a check written on
    2026-12-09 and was declined for exactly that on 2026-12-21, with nobody looking in between.
    Reading the default tiles takes seconds per airport, hence a few processes."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    ids = [i for i in sorted(p.parent.name for p in config.AIRPORTS_DIR.glob("*/status.json"))
           if state.load(i).get("uploaded")]
    bad = 0
    with ProcessPoolExecutor(max_workers=min(6, max(1, (os.cpu_count() or 2) // 2))) as pool:
        for f in as_completed([pool.submit(check_one, i) for i in ids]):
            text, problem = f.result()
            bad += problem
            if text:
                print(text, flush=True)
    print(f"{len(ids)} uploaded airport(s), {bad} with problems")
    return bad
