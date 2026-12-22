"""Reserve an airport ID (and its place) before any slow work, so parallel sessions never share one.

The airports folder itself is the registry. A claim is `airports/<ID>/claim.json`, created with an
exclusive open; a temporary ID is taken with an exclusive mkdir, so two processes can never get the
same number. The claim is written *before* the neighbours are read: of two sessions that start on
the same place at the same moment, at least one sees the other.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from . import aptdat, config

TEMP_PREFIX = "XUKL"
NEAR_M = 1000.0
CLAIM = "claim.json"


class ClaimError(RuntimeError):
    pass


def _names(folder: Path) -> list[str]:
    return [p.name for p in folder.iterdir()] if folder.is_dir() else []


def _scenery_dir() -> Path | None:
    try:
        return config.CUSTOM_SCENERY
    except SystemExit:      # X-Plane is not configured on this machine
        return None


def next_number(prefix: str = TEMP_PREFIX) -> int:
    """One above the highest number used in airports/ or by an installed OttoUpdater_* package.

    Gaps are not filled: a deleted draft may still be named in notes or in scenery packs."""
    scenery = _scenery_dir()
    names = _names(config.AIRPORTS_DIR) + (_names(scenery) if scenery else [])
    rx = re.compile(rf"^(?:{re.escape(config.PACKAGE_PREFIX)}|{re.escape(config.LEGACY_PACKAGE_PREFIX)})?{re.escape(prefix)}(\d{{3}})(?!\d)", re.I)
    return max((int(m[1]) for m in map(rx.match, names) if m), default=0) + 1


def _write(ident: str, data: dict, mode: str) -> None:
    with open(config.airport_dir(ident) / CLAIM, mode, encoding="utf-8") as fh:
        json.dump({"id": ident, "at": time.strftime("%Y-%m-%d %H:%M:%S"), **data}, fh, ensure_ascii=False)


def claim_temp(prefix: str = TEMP_PREFIX, **data) -> str:
    """Take the next free temporary ID; a number lost to another session is skipped."""
    prefix = prefix.upper()
    config.AIRPORTS_DIR.mkdir(parents=True, exist_ok=True)
    for n in range(next_number(prefix), 1000):
        ident = f"{prefix}{n:03d}"
        try:
            os.mkdir(config.airport_dir(ident))
            _write(ident, data, "x")
        except FileExistsError:
            continue
        return ident
    raise ClaimError(f"no free temporary ID left in {prefix}001-{prefix}999")


def claim(ident: str, **data) -> None:
    """Take an explicit ID. Fails if it is seeded or being seeded by another session."""
    base = config.airport_dir(ident)
    base.mkdir(parents=True, exist_ok=True)
    try:
        _write(ident, data, "x")
    except FileExistsError:
        raise ClaimError(f"{ident} is being created by another session ({_describe(base)}). If that session "
                         f"is dead, delete {base / CLAIM}") from None
    if (base / "work").exists():    # seeded between the caller's check and the claim
        (base / CLAIM).unlink()
        raise FileExistsError(f"{base} already exists (use --force to re-seed)")


def locate(ident: str, lat: float, lon: float, name: str | None = None) -> None:
    """Record the place in the claim, so other sessions see it."""
    tmp = config.airport_dir(ident) / (CLAIM + ".tmp")
    tmp.write_text(json.dumps({"id": ident, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                               "lat": lat, "lon": lon, "name": name}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, config.airport_dir(ident) / CLAIM)


def release(ident: str, created_dir: bool) -> None:
    """Drop a claim after a failure. A folder this claim created is removed only if nothing else is in it."""
    base = config.airport_dir(ident)
    (base / CLAIM).unlink(missing_ok=True)
    if created_dir and base.is_dir() and not any(base.iterdir()):
        base.rmdir()


def done(ident: str) -> None:
    """The airport is seeded: gateway.json now carries its place."""
    (config.airport_dir(ident) / CLAIM).unlink(missing_ok=True)


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _place(base: Path) -> tuple[float, float, str] | None:
    c, a = _json(base / CLAIM), _json(base / "gateway.json").get("airport") or {}
    for d, la, lo, nm in ((c, "lat", "lon", "name"), (a, "latitude", "longitude", "airportName")):
        if d.get(la) is not None and d.get(lo) is not None:
            return float(d[la]), float(d[lo]), d.get(nm) or ""
    return None


def _describe(base: Path) -> str:
    c = _json(base / CLAIM)
    return f"'{c.get('name') or '?'}', claimed {c.get('at') or 'just now'}"


def neighbours(ident: str, lat: float, lon: float, radius_m: float = NEAR_M) -> list[tuple[float, str, str]]:
    """Local airports (seeded or being seeded) within radius_m: [(metres, ID, name)], nearest first."""
    out = []
    for base in config.AIRPORTS_DIR.iterdir():
        # '<ID>_before_rework', '<ID>_<scenery id>' are backups of an airport that is listed itself
        if base.name.upper() == ident.upper() or "_" in base.name or not base.is_dir():
            continue
        p = _place(base)
        if p and (d := aptdat.dist_m((lat, lon), p[:2])) <= radius_m:
            out.append((d, base.name, p[2]))
    return sorted(out)


def guard_place(ident: str, lat: float, lon: float, name: str | None = None, allow_near: bool = False) -> list[str]:
    """Publish the place of `ident`, then refuse it if another local airport is already there."""
    locate(ident, lat, lon, name)
    near = neighbours(ident, lat, lon)
    lines = [f"local airport {i} '{n}' is {d:.0f} m away" for d, i, n in near]
    if near and not allow_near:
        raise ClaimError("; ".join(lines) + " - probably the same airport, maybe in another session: continue "
                         "there, or pass --allow-near if this really is a different one")
    return ["WARNING: " + s for s in lines]
