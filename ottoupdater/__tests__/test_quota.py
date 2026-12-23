from datetime import datetime, timedelta, timezone

import pytest

from ottoupdater import config, gateway, quota, state

# Our real uploads (UTC, from the Gateway) around the two refusals.
HISTORY = {
    "XUK0018": "2026-12-20T03:20:00", "XUK0054": "2026-12-21T05:11:09", "XUK006B": "2026-12-21T05:12:01",
    "XUK0060": "2026-12-21T05:43:01", "XUK0029": "2026-12-21T06:24:24", "XUK001Q": "2026-12-21T06:33:46",
    "LHHO": "2026-12-22T15:52:45", "LUBM": "2026-12-22T15:57:20", "XUK005I": "2026-12-22T16:04:51",
    "EFLR": "2026-12-22T16:05:40", "EFPJ": "2026-12-22T16:22:45",
}


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


@pytest.fixture
def at(tmp_path, monkeypatch):
    """recent() as it was at a moment: only uploads made by then are recorded."""
    monkeypatch.setitem(config._RESOLVED, "airports_dir", (tmp_path, "test"))
    ids = {i: n for n, i in enumerate(HISTORY)}
    monkeypatch.setattr(gateway, "airport_or_none", lambda i: {"scenery": [
        {"sceneryId": 1000, "userName": "other", "dateUploaded": HISTORY[i] + ".000Z"},
        {"sceneryId": ids[i], "userName": "me", "dateUploaded": HISTORY[i] + ".000Z"}]})

    def run(moment):
        now = utc(moment)
        for i, t in HISTORY.items():
            if utc(t) < now:
                (tmp_path / i).mkdir(exist_ok=True)
                rec = (utc(t) + timedelta(minutes=1)).astimezone().strftime("%Y-%m-%d %H:%M:%S")
                state.save(i, {"uploaded": {"at": rec, "scenery_id": ids[i]}})
        return quota.recent(now)
    return run


@pytest.mark.parametrize("moment, left", [
    ("2026-12-22T00:22:47", 0),     # refused: LHHO
    ("2026-12-22T15:52:44", 5),     # passed: LHHO
    ("2026-12-22T16:22:44", 1),     # passed: EFPJ, the fifth
    ("2026-12-23T00:24:58", 0),     # refused: LUBL
    ("2026-12-23T15:52:46", 1),     # LHHO is older than 24 h
])
def test_left_matches_what_the_gateway_did(at, moment, left):
    ups, exact = at(moment)
    assert exact and quota.left(ups) == left


def test_report_warns_and_says_when_a_slot_opens(at):
    text = quota.report(*at("2026-12-23T00:24:58"))
    assert text.startswith("WARNING") and "0 of 5 left" in text
    assert f"{utc('2026-12-23T15:52:45').astimezone():%Y-%m-%d %H:%M}" in text


def test_over_the_limit_waits_until_fewer_than_limit_remain():
    t0 = utc("2026-12-10T00:00:00")
    ups = [(t0 + timedelta(hours=h), "A") for h in range(7)]
    assert f"{(t0 + timedelta(hours=26)).astimezone():%Y-%m-%d %H:%M}" in quota.report(ups)


def test_offline_falls_back_to_recorded_times(at, monkeypatch):
    at("2026-12-23T00:24:58")
    def boom(i):
        raise OSError("offline")
    monkeypatch.setattr(gateway, "airport_or_none", boom)
    ups, exact = quota.recent(utc("2026-12-23T00:24:58"))
    assert not exact and quota.left(ups) == 0


def test_warning_never_raises(monkeypatch):
    monkeypatch.setattr(quota, "recent", lambda now: 1 / 0)
    assert "not checked" in quota.warning()


def test_ready_needs_current_approval_and_validation(tmp_path, monkeypatch):
    monkeypatch.setitem(config._RESOLVED, "airports_dir", (tmp_path, "test"))
    monkeypatch.setattr(state, "content_hash", lambda i: "h")
    ok = {"approved": {"content_hash": "h"}, "wed_validated": {"content_hash": "h"}}
    assert quota.ready({
        "GO": ok, "XUKL009": ok, "DONE": {**ok, "uploaded": {"content_hash": "h"}}, "NEW": {},
        "EDITED": {k: {"content_hash": "old"} for k in ok},
        "REDONE": {**ok, "uploaded": {"content_hash": "old"}}}) == ["GO", "REDONE"]
