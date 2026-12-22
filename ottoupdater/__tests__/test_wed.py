import contextlib
import os

import pytest

from ottoupdater import wed

PROJECT = """<?xml version="1.0"?>
<doc><objects>
<object class="WED_Select" id="2" parent_id="1"><children/><selection>{sel}</selection></object>
<object class="WED_Airport" id="5" parent_id="4"><children><child id="34"/></children>
  <airport icao="XEP000C" scenery_id="{sid}"/></object>
<object class="WED_ObjPlacement" id="34" parent_id="5"><children/>
  <point latitude="{lat}" longitude="22.3" heading="0.0"/></object>
</objects></doc>
"""


def project(sel='<sel id="5"/>', sid="997", lat="49.49", reverse=False):
    text = PROJECT.format(sel=sel, sid=sid, lat=lat)
    if reverse:  # WED may write the same objects in another order
        head, body = text.split("<objects>")
        objs, tail = body.split("</objects>")
        parts = [p for p in objs.split("<object ")[1:]]
        text = head + "<objects>\n" + "".join("<object " + p for p in reversed(parts)) + "</objects>" + tail
    return text


def test_canonical_ignores_selection_order_and_scenery_id():
    a = wed.canonical_project(project())
    assert a == wed.canonical_project(project(sel='<sel id="34"/>', sid="-1", reverse=True))


def test_canonical_sees_real_edits():
    assert wed.canonical_project(project()) != wed.canonical_project(project(lat="49.50"))


@pytest.fixture
def pkg(tmp_path, monkeypatch):
    monkeypatch.setattr(wed, "package_dir", lambda icao: tmp_path)
    return tmp_path


def _write(p, text, t):
    p.write_text(text, encoding="utf-8")
    os.utime(p, ns=(t, t))


def _snap(pkg):
    rpt = pkg / "validation_report.txt"
    return wed._snapshot_if_new_report(rpt, pkg / "earth.wed.xml", pkg / "earth.wed.xml.validated", None)


def test_report_after_save_is_current(pkg):
    _write(pkg / "earth.wed.xml", project(), 1_000)
    _write(pkg / "validation_report.txt", "", 2_000)
    assert wed.report_is_current("X")[0]


def test_save_after_validate_with_selection_only_is_current(pkg):
    _write(pkg / "earth.wed.xml", project(), 1_000)
    _write(pkg / "validation_report.txt", "", 2_000)
    _snap(pkg)
    _write(pkg / "earth.wed.xml", project(sel='<sel id="34"/>', reverse=True), 3_000)
    ok, why = wed.report_is_current("X")
    assert ok and "selection" in why


def test_save_after_validate_with_edit_is_not_current(pkg):
    _write(pkg / "earth.wed.xml", project(), 1_000)
    _write(pkg / "validation_report.txt", "", 2_000)
    _snap(pkg)
    _write(pkg / "earth.wed.xml", project(lat="49.50"), 3_000)
    assert not wed.report_is_current("X")[0]


def test_no_snapshot_when_validated_unsaved_changes(pkg):
    _write(pkg / "validation_report.txt", "", 2_000)
    _write(pkg / "earth.wed.xml", project(), 3_000)  # first save only after Validate
    _snap(pkg)
    assert not (pkg / "earth.wed.xml.validated").exists()
    assert not wed.report_is_current("X")[0]


def test_stale_snapshot_from_older_report_is_ignored(pkg):
    _write(pkg / "earth.wed.xml", project(), 1_000)
    _write(pkg / "validation_report.txt", "", 2_000)
    _snap(pkg)
    _write(pkg / "validation_report.txt", "", 2_500)  # new report not seen by the watcher
    _write(pkg / "earth.wed.xml", project(), 3_000)
    assert not wed.report_is_current("X")[0]


def test_validate_before_first_save_warns_while_wed_is_open(tmp_path, capsys):
    rpt = tmp_path / "validation_report.txt"
    rpt.write_text("")
    wed._snapshot_if_new_report(rpt, tmp_path / "earth.wed.xml", tmp_path / "earth.wed.xml.validated", None)
    assert "VALIDATED BEFORE SAVE" in capsys.readouterr().out


def test_open_for_upload(monkeypatch):
    monkeypatch.setattr(wed.config, "package_name", lambda icao: "OttoUpdater_X_Name")
    for cmds, want in (([], False),
                       (["WED.exe --package=OttoUpdater_X_Name"], True),
                       (["WED.exe --package=OttoUpdater_X_Name --gateway_api_url=http://127.0.0.1:1/"], False),
                       (["WED.exe --package=OttoUpdater_Y"], False)):
        monkeypatch.setattr(wed, "running_cmdlines", lambda c=cmds: c)
        assert wed.open_for_upload("X") is want


class TestHiddenInstall:
    """WED turns a package's apt.dat + DSF into a project when there is no earth.wed.xml yet, so an
    installed draft plus Import from Gateway gave every element twice (XUKL039)."""

    def _setup(self, monkeypatch, tmp_path):
        monkeypatch.setattr(wed, "package_dir", lambda icao: tmp_path / "package")
        nav = tmp_path / "package" / "Earth nav data"
        (nav / "+40+030").mkdir(parents=True)
        (nav / "apt.dat").write_text("installed")
        (nav / "+40+030" / "+48+033.dsf").write_text("dsf")
        return nav

    def test_hidden_during_the_session_and_restored(self, monkeypatch, tmp_path):
        nav = self._setup(monkeypatch, tmp_path)
        with wed.hidden_install("XTST"):
            assert not nav.exists()
        assert (nav / "apt.dat").read_text() == "installed"
        assert (nav / "+40+030" / "+48+033.dsf").read_text() == "dsf"
        assert [p.name for p in tmp_path.iterdir()] == ["package"]

    def test_restored_when_the_session_fails(self, monkeypatch, tmp_path):
        nav = self._setup(monkeypatch, tmp_path)
        with pytest.raises(RuntimeError), wed.hidden_install("XTST"):
            raise RuntimeError("WED did not start")
        assert (nav / "apt.dat").read_text() == "installed"

    def test_leftover_of_a_crashed_session_is_restored(self, monkeypatch, tmp_path):
        nav = self._setup(monkeypatch, tmp_path)
        nav.rename(tmp_path / "package_installed_hidden")  # killed before the restore
        with wed.hidden_install("XTST"):
            assert not nav.exists()
        assert (nav / "apt.dat").read_text() == "installed"

    def test_files_exported_by_wed_are_kept(self, monkeypatch, tmp_path):
        nav = self._setup(monkeypatch, tmp_path)
        with wed.hidden_install("XTST"):
            nav.mkdir()
            (nav / "apt.dat").write_text("exported by WED")
        assert (nav / "apt.dat").read_text() == "exported by WED"
        kept = [p for p in tmp_path.iterdir() if p.name != "package"]
        assert len(kept) == 1 and (kept[0] / "apt.dat").read_text() == "installed"

    def test_nothing_installed(self, monkeypatch, tmp_path):
        monkeypatch.setattr(wed, "package_dir", lambda icao: tmp_path / "package")
        (tmp_path / "package").mkdir()
        with wed.hidden_install("XTST"):
            pass
        assert not list((tmp_path / "package").iterdir())

    def test_import_session_hides_the_install(self, monkeypatch, tmp_path):
        nav = self._setup(monkeypatch, tmp_path)
        seen = []
        monkeypatch.setattr(wed, "is_running", lambda: False)
        monkeypatch.setattr(wed, "ensure_package", lambda icao: tmp_path / "package")
        monkeypatch.setattr(wed, "isolated_gateway_cache", lambda icao: contextlib.nullcontext())
        monkeypatch.setattr(wed, "_import_session", lambda icao: seen.append(nav.exists()))
        assert wed.import_session("XTST") is False  # nothing saved
        assert seen == [False]
        assert (nav / "apt.dat").exists()


@pytest.mark.skipif(os.name != "nt", reason="junctions are Windows only")
def test_stale_links_finds_packages_with_the_old_prefix(tmp_path, monkeypatch):
    import _winapi
    scenery, target = tmp_path / "Custom Scenery", tmp_path / "package"
    scenery.mkdir()
    target.mkdir()
    for name in ("GWUP_XTST_Name", "OttoUpdater_XTST", "OttoUpdater_XTST_Name", "GWUP_XTST2_Other"):
        _winapi.CreateJunction(str(target), str(scenery / name))
    monkeypatch.setattr(wed.config, "CUSTOM_SCENERY", scenery, raising=False)
    monkeypatch.setattr(wed.config, "package_name", lambda icao: "OttoUpdater_XTST_Name")
    assert {p.name for p in wed.stale_links("xtst")} == {"GWUP_XTST_Name", "OttoUpdater_XTST"}
