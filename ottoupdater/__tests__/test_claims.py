import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from ottoupdater import __main__ as cli
from ottoupdater import claims, config, newapt

LAT, LON = 49.46236, 31.868534


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    airports = tmp_path / "airports"
    scenery = tmp_path / "xp" / "Custom Scenery"
    airports.mkdir()
    scenery.mkdir(parents=True)
    monkeypatch.setitem(config._RESOLVED, "airports_dir", (airports, "test"))
    monkeypatch.setitem(config._RESOLVED, "xplane_root", (tmp_path / "xp", "test"))
    # no network, no X-Plane data
    monkeypatch.setattr(newapt, "listed", lambda i: None)
    monkeypatch.setattr(newapt, "ourairports", lambda i: None)
    monkeypatch.setattr(newapt, "cifp_runways", lambda i: {})
    monkeypatch.setattr(newapt, "gateway_neighbours", lambda *a: [])
    monkeypatch.setattr(newapt, "nearest_gateway_meta", lambda *a: {})
    return airports, scenery


def seeded(airports, ident, lat, lon, name="X"):
    (airports / ident / "work").mkdir(parents=True)
    (airports / ident / "gateway.json").write_text(
        json.dumps({"airport": {"latitude": lat, "longitude": lon, "airportName": name}}), encoding="utf-8")


def test_temp_id_follows_folders_and_installed_packages(dirs):
    airports, scenery = dirs
    assert newapt.create(None, LAT, LON, "First", temp="XUKL")["id"] == "XUKL001"
    (airports / "XUKL007_before_rework").mkdir()
    (scenery / "OttoUpdater_XUKL010_Name").mkdir()
    (scenery / "GWUP_XUKL011_Name").mkdir()       # installed before the rename
    (scenery / "OttoUpdater_XUKL0999").mkdir()     # four digits: not one of ours
    res = newapt.create(None, LAT + 1, LON, "Second", temp="XUKL")
    assert res["id"] == "XUKL012"
    assert (airports / "XUKL012" / "work" / "XUKL012.dat").exists()
    assert not (airports / "XUKL012" / claims.CLAIM).exists()


def test_parallel_threads_get_different_ids(dirs, monkeypatch):
    monkeypatch.setattr(claims, "next_number", lambda prefix: 1)    # all start from the same stale listing
    with ThreadPoolExecutor(16) as ex:
        ids = list(ex.map(lambda i: claims.claim_temp("XUKL", name=str(i)), range(40)))
    assert len(set(ids)) == 40


def test_parallel_processes_get_different_ids(dirs):
    airports, _ = dirs
    env = {**os.environ, "OTTOUPDATER_AIRPORTS_DIR": str(airports), "PYTHONPATH": str(Path(config.__file__).parents[1])}
    code = "from ottoupdater import claims\nfor _ in range(10): print(claims.claim_temp())"
    ps = [subprocess.Popen([sys.executable, "-W", "ignore", "-c", code], env=env, text=True,
                           stdout=subprocess.PIPE) for _ in range(4)]
    ids = [i for p in ps for i in p.communicate(timeout=60)[0].split()]
    assert len(ids) == 40 and len(set(ids)) == 40


def test_same_place_is_refused_and_the_claim_released(dirs):
    airports, _ = dirs
    seeded(airports, "XUKL001", LAT, LON, "Orshanets")
    with pytest.raises(claims.ClaimError, match="XUKL001 'Orshanets'"):
        newapt.create(None, LAT + 0.005, LON, "Again", temp="XUKL")     # 556 m
    assert not (airports / "XUKL002").exists()
    res = newapt.create(None, LAT + 0.005, LON, "Again", temp="XUKL", allow_near=True)
    assert res["id"] == "XUKL002" and any("XUKL001" in r for r in res["report"])
    assert newapt.create(None, LAT + 0.02, LON, "Far", temp="XUKL")["id"] == "XUKL003"


def test_place_claimed_by_a_running_session_is_seen(dirs):
    other = claims.claim_temp("XUKL", name="Running")
    claims.locate(other, LAT, LON, "Running")
    with pytest.raises(claims.ClaimError, match="Running"):
        newapt.create("UKXX", LAT, LON, "Same place")


def test_place_from_gateway_is_checked_too(dirs, monkeypatch):
    airports, _ = dirs
    seeded(airports, "XUKL001", LAT, LON)
    monkeypatch.setattr(newapt, "listed", lambda i: {"AirportName": "N", "Latitude": LAT, "Longitude": LON})
    monkeypatch.setattr(newapt, "gateway_listing", lambda i: None)
    with pytest.raises(claims.ClaimError, match="XUKL001"):
        newapt.create("XUK0001")


def test_backups_are_not_neighbours(dirs):
    airports, _ = dirs
    seeded(airports, "UKK4L_before_rework_20261220", LAT, LON)
    assert claims.neighbours("XUKL001", LAT, LON) == []


def test_explicit_id_held_by_another_session(dirs):
    airports, _ = dirs
    claims.claim("UKXX", name="Other")
    with pytest.raises(claims.ClaimError, match="'Other'"):
        newapt.create("ukxx", LAT, LON, "Mine")
    assert json.loads((airports / "UKXX" / claims.CLAIM).read_text(encoding="utf-8"))["name"] == "Other"


def test_seeded_id_is_kept_without_force(dirs):
    airports, _ = dirs
    newapt.create("UKXX", LAT, LON, "One")
    with pytest.raises(FileExistsError):
        newapt.create("UKXX", LAT, LON, "Two")
    assert " One" in (airports / "UKXX" / "work" / "UKXX.dat").read_text(encoding="utf-8")
    newapt.create("UKXX", LAT, LON, "Two", force=True)
    assert " Two" in (airports / "UKXX" / "work" / "UKXX.dat").read_text(encoding="utf-8")


def test_id_is_held_while_data_is_being_downloaded(dirs, monkeypatch):
    def slow(ident):    # another session starts during our network requests
        monkeypatch.setattr(newapt, "listed", lambda i: None)
        with pytest.raises(claims.ClaimError):
            newapt.create("UKXX", LAT + 1, LON, "Second")
    monkeypatch.setattr(newapt, "listed", slow)
    assert newapt.create("UKXX", LAT, LON, "First")["id"] == "UKXX"


def test_failure_releases_the_claim_but_keeps_other_files(dirs):
    airports, _ = dirs
    (airports / "UKXX").mkdir()
    (airports / "UKXX" / "photo.png").write_text("x")
    for ident in ("UKXX", "UKYY"):
        with pytest.raises(RuntimeError, match="no data"):
            newapt.create(ident)
    assert [p.name for p in (airports / "UKXX").iterdir()] == ["photo.png"]
    assert not (airports / "UKYY").exists()


@pytest.mark.parametrize("argv", [["new"], ["new", "UKXX", "--temp"], ["new", "--temp", "--force"],
                                  ["new", "--temp", "--lat", "49"]])
def test_cli_rejects_unclear_calls(dirs, argv):
    with pytest.raises(SystemExit, match="ottoupdater new"):
        cli.main(argv)
    assert not list(dirs[0].iterdir())


def test_cli_prints_the_id(dirs, capsys):
    cli.main(["new", "--temp", "--lat", str(LAT), "--lon", str(LON), "--name", "[H] Test"])
    assert "XUKL001" in capsys.readouterr().out
    assert (dirs[0] / "XUKL001" / "status.json").exists()
