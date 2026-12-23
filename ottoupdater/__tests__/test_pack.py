from ottoupdater import pack

TXT = """PROPERTY sim/west -180
PROPERTY sim/east 180
PROPERTY sim/north 90
PROPERTY sim/south -90
PROPERTY sim/overlay 1
OBJECT_DEF lib/a.obj
BEGIN_POLYGON 0 255 2
BEGIN_WINDING
POLYGON_POINT 25.03 48.55
POLYGON_POINT 25.04 48.56
END_WINDING
END_POLYGON
OBJECT 0 25.05 48.57 90
"""


def test_tiles_and_bounds():
    assert pack.tiles(TXT) == {(48, 25)}
    out = pack.tile_text(TXT, 48, 25)
    assert "PROPERTY sim/west 25\n" in out and "PROPERTY sim/east 26\n" in out
    assert "PROPERTY sim/south 48\n" in out and "PROPERTY sim/north 49\n" in out
    assert "-180" not in out


def test_tile_path():
    assert pack.tile_path(48, 25) == "+40+020/+48+025.dsf"
    assert pack.tile_path(-34, -58) == "-40-060/-34-058.dsf"


def test_two_tiles_detected():
    assert len(pack.tiles(TXT + "OBJECT 0 26.01 48.57 0\n")) == 2


def test_tile_from_exclusions_only():
    # a layout whose DSF holds only exclusion zones still needs its tile (XUKL118)
    txt = "PROPERTY sim/overlay 1\nPROPERTY sim/exclude_for 32.831016/45.585257/32.831633/45.585839\n"
    assert pack.tiles(txt) == {(45, 32)}


def test_tile_from_agl_object():
    assert pack.tiles("OBJECT_AGL 0 25.05 48.57 9.6 90\n") == {(48, 25)}


def test_object_heights_keep_their_fraction():
    """DSFTool cuts OBJECT_AGL to whole metres unless the text sets HEIGHTS (XUKL492: 6.2 -> 6.0)."""
    out = pack.tile_text("OBJECT_AGL 0 25.05 48.57 6.2 90\nOBJECT_AGL 0 25.05 48.57 -1.2 90\n", 48, 25)
    assert "HEIGHTS 0.03125 -2\n" in out
    assert "HEIGHTS" not in pack.tile_text("OBJECT 0 25.05 48.57 90\n", 48, 25)
    own = pack.tile_text("HEIGHTS 0.5 0\nOBJECT_AGL 0 25.05 48.57 6.2 90\n", 48, 25)
    assert own.count("HEIGHTS") == 1
