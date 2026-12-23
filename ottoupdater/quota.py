"""How many uploads the Gateway should still take from this account today.

The Gateway refuses with "403 Too Many Airports recently submitted" and documents no limit. LIMIT per
WINDOW is inferred from our own uploads: both refusals (2026-12-22 00:22Z, 2026-12-23 00:24Z) came with
exactly 5 uploads in the 24 h before, and the next upload passed once those were older than 24 h.
On 2026-12-10 far more got through, so the limit is newer than that, or can change: this module only
warns, it never blocks an upload.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import config, gateway, state
from .claims import TEMP_PREFIX

LIMIT = 5
WINDOW = timedelta(hours=24)


def _recorded_at(st: dict) -> datetime:
    return datetime.strptime(st["uploaded"]["at"], "%Y-%m-%d %H:%M:%S").astimezone()


def _uploads_of(icao: str, st: dict) -> tuple[list[tuple[datetime, str]], bool]:
    """(uploads of one airport by the account that made the recorded one, dates are the Gateway's)."""
    try:
        rows = (gateway.airport_or_none(icao) or {}).get("scenery", [])
        user = next(r["userName"] for r in rows if r["sceneryId"] == st["uploaded"]["scenery_id"])
        return [(datetime.fromisoformat(r["dateUploaded"]), icao) for r in rows
                if r["userName"] == user and r.get("dateUploaded")], True
    except Exception:       # offline, 503, not listed yet: the time of `ottoupdater uploaded` is close enough
        return [(_recorded_at(st), icao)], False


def _states() -> dict[str, dict]:
    return {p.parent.name: state.load(p.parent.name)
            for p in sorted(config.get("airports_dir").glob("*/status.json"))}


def recent(now: datetime, states: dict[str, dict] | None = None) -> tuple[list[tuple[datetime, str]], bool]:
    """Uploads inside the window, oldest first, and whether all dates came from the Gateway.

    Only uploads recorded with `ottoupdater uploaded` are known; the record is never older than the upload."""
    states = _states() if states is None else states
    ids = [i for i, st in states.items() if st.get("uploaded") and _recorded_at(st) > now - WINDOW]
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda i: _uploads_of(i, states[i]), ids))
    ups = sorted(u for us, _ in found for u in us if now - WINDOW < u[0] <= now)
    return ups, all(exact for _, exact in found)


def ready(states: dict[str, dict]) -> list[str]:
    """Airports approved and WED-validated as they are now, and not uploaded in that state.

    Drafts under a temporary ID are left out: they need a Gateway code first."""
    out = []
    for icao, st in states.items():
        if icao.startswith(TEMP_PREFIX):
            continue
        h = st.get("approved", {}).get("content_hash")
        if (h and h == st.get("wed_validated", {}).get("content_hash")
                and h != st.get("uploaded", {}).get("content_hash") and h == state.content_hash(icao)):
            out.append(icao)
    return out


def left(ups: list) -> int:
    return max(0, LIMIT - len(ups))


def report(ups: list[tuple[datetime, str]], exact: bool = True) -> str:
    n = left(ups)
    head = f"Gateway upload limit: {n} of {LIMIT} left ({len(ups)} uploaded in the last 24 h)"
    if n == 0:
        opens = ups[len(ups) - LIMIT][0] + WINDOW
        head = (f"WARNING: {head}. Another upload will probably get '403 Too Many Airports recently submitted'"
                f" until {opens.astimezone():%Y-%m-%d %H:%M}")
    elif n == 1:
        head = f"WARNING: {head}: this is the last one, choose which airport matters most"
    lines = [head]
    lines += [f"  {i:8} uploaded {t.astimezone():%m-%d %H:%M}, stops counting {(t + WINDOW).astimezone():%m-%d %H:%M}"
              for t, i in ups]
    if not exact:
        lines.append("  (some times are from status.json: the Gateway did not answer)")
    lines.append("  Limit inferred from past refusals; uploads not recorded with 'ottoupdater uploaded' are not counted.")
    return "\n".join(lines)


def warning(now: datetime | None = None) -> str:
    """report() for the upload commands: a failure here must not stop them."""
    try:
        return report(*recent(now or datetime.now(timezone.utc)))
    except Exception as e:
        return f"WARNING: upload limit not checked: {e}"
