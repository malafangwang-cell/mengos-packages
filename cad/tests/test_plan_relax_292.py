"""2.9.2 零件计划写法放宽：线上减速器装配 cad.assemble 报 BAD_INPUT（prism 不认 at、箱座第 25 行“应当是一个数，实际是 =”），
本机用写计划的同款模型复现出的写法，逐条补成工具认得的写法。以前能建的计划结果不变。
"""
import math

import pytest

import builder
from cad_dsl import DslError, parse

HEX = "(8,0) (4,6.928) (-4,6.928) (-8,0) (-4,-6.928) (4,-6.928)"


def solid(plan):
    return builder.build(parse("material 45\n" + plan)).part


def box_of(plan):
    b = solid(plan).bounding_box()
    return [round(v, 3) for v in (b.min.X, b.min.Y, b.min.Z, b.max.X, b.max.Y, b.max.Z)]


def err(plan):
    with pytest.raises(DslError) as e:
        builder.build(parse("material 45\n" + plan))
    return e.value


# ---------------------------------------------------------------- let
@pytest.mark.parametrize("line", [
    "let L=424, W=174, H=140",
    "let L=424 W=174 H=140",
    "let L=424; let W=174; let H=140",
    "L=424\nW=174\nH=140",
])
def test_several_lets_on_a_line(line):
    assert box_of(line + "\nb: box L W H") == [0, 0, 0, 424, 174, 140]


def test_semicolon_separates_statements_on_one_line():
    st = parse("units mm; material Q235\nb: box 1 2 3")
    assert [s.op for s in st] == ["units", "material", "box"]
    assert all(s.line == 1 for s in st[:2])


def test_stray_equals_hints_let():
    e = err("let a == 1\nb: box 1 1 1")
    assert "实际是“=”" in e.message and "let" in e.hint


def test_let_still_rejects_trailing_junk():
    assert "多了" in err("let a = 1 2\nb: box 1 1 1").message


# ---------------------------------------------------------------- prism / polygon 的 at
def test_prism_at_translates_whole_solid():
    assert box_of(f"h: prism {HEX} h=7 at=(0,0,40)") == [-8, -6.928, 40, 8, 6.928, 47]
    assert box_of(f"h: prism {HEX} h=7 off=40") == [-8, -6.928, 40, 8, 6.928, 47]


def test_polygon_at_three_numbers_is_base_center():
    assert box_of("h: polygon n=6 s=13.9 h=7 at=(10,0,40)")[2:3] == [40]
    b = solid("h: polygon n=6 s=13.9 h=7 at=(10,0,40)").bounding_box()
    assert math.isclose((b.min.X + b.max.X) / 2, 10, abs_tol=1e-6)


def test_polygon_at_two_numbers_unchanged():
    assert box_of("h: polygon n=6 s=13.9 h=7 at=(10,0)")[2] == 0


def test_polygon_axis_is_plane():
    assert box_of("h: polygon n=6 s=10 h=7 axis=y") == box_of("h: polygon n=6 s=10 h=7 plane=xz")


# ---------------------------------------------------------------- 孔
BODY = "b: box 100 50 40 at=(-50,0,-40)\n"
REF = solid(BODY + "h: hole d=20 at=(0,0,-20) dir=(0,1,0) through").volume


def test_through_hole_axis_is_dir():
    assert math.isclose(solid(BODY + "h: hole d=20 axis=y at=(0,0,-20) through").volume, REF, rel_tol=1e-9)


def test_through_hole_dir_word():
    assert math.isclose(solid(BODY + "h: hole d=20 dir=y at=(0,0,-20) through").volume, REF, rel_tol=1e-9)


def test_axis_with_from_agreeing_is_fine():
    assert math.isclose(solid(BODY + "h: hole d=20 axis=y from=front at=(0,-20) through").volume, REF, rel_tol=1e-9)


def test_axis_with_from_disagreeing_errs():
    assert "不一致" in err(BODY + "h: hole d=20 axis=x from=front at=(0,-20) through").message


def test_axis_from_conflict_hint_gives_both_ways():
    # 2.9.5：提示给出两种写法，方向随 axis（线上减速器 axis=y from=top）
    e = err(BODY + "h: hole d=20 axis=y from=top at=(0,0) through")
    assert "axis=y" in e.hint and "from=front" in e.hint and "from=back" in e.hint and "(x,y,z)" in e.hint
    e = err(BODY + "h: hole d=20 axis=x from=top at=(0,0) through")
    assert "from=left" in e.hint and "from=right" in e.hint


def test_blind_hole_axis_asks_for_dir():
    assert "dir=" in err(BODY + "h: hole d=20 axis=y at=(0,0,-20) depth=10").message


def test_face_hole_at_point_takes_face_coords():
    a = solid(BODY + "h: hole d=10 at=(20,20,0) from=top through").volume
    b = solid(BODY + "h: hole d=10 at=(20,20) from=top through").volume
    assert math.isclose(a, b, rel_tol=1e-9)


def test_dir_miss_reports_part_range():
    e = err(BODY + "h: hole d=10 at=(500,0,0) dir=(0,0,1) through")
    assert "零件的范围" in e.message and "x -50…50" in e.message


# ---------------------------------------------------------------- 按名字加减与别名
def test_cut_by_name():
    v = solid("outer: cylinder d=62 h=16\ninner: cylinder d=30 h=16\ncut inner").volume
    assert math.isclose(v, math.pi / 4 * (62 ** 2 - 30 ** 2) * 16, rel_tol=1e-6)


def test_add_by_name_is_union():
    a = solid(f"rod: cylinder d=10 h=40\nhead: prism {HEX} h=7 at=(0,0,40)\nadd rod head").volume
    b = solid(f"rod: cylinder d=10 h=40\nhead: prism {HEX} h=7 at=(0,0,40)").volume
    assert math.isclose(a, b, rel_tol=1e-9)


def test_cut_unknown_name_errs():
    assert "不是前面已建的实体" in err("b: box 1 1 1\ncut nothing").message


def test_cut_machining_op():
    a = solid("d: cylinder d=82 h=10\ncut hole d=32 through").volume
    b = solid("d: cylinder d=82 h=10\nhole d=32 through").volume
    assert math.isclose(a, b, rel_tol=1e-9)


def test_cyl_alias():
    assert box_of("c: cyl d=10 h=5") == box_of("c: cylinder d=10 h=5")


def test_cut_by_name_wins_over_machining_word():
    v = solid("disc: cylinder d=82 h=10\nhole: cylinder d=32 h=10\ncut hole").volume
    assert math.isclose(v, math.pi / 4 * (82 ** 2 - 32 ** 2) * 10, rel_tol=1e-6)


def test_name_after_cut():
    a = solid("b: box 10 10 10\ncut inner: box 4 4 4 at=(3,3,6)").volume
    assert math.isclose(a, 1000 - 64, rel_tol=1e-9)
    assert [s.name for s in parse("b: box 10 10 10\ncut inner: box 4 4 4")] == ["b", "inner"]


def test_double_slash_comment():
    assert box_of("// 箱体\nb: box 1 2 3 // 外形") == [0, 0, 0, 1, 2, 3]


def test_axis_misses_part_names_the_coordinate():
    # 2.9.6：孔轴碰不到零件时说出是哪个坐标越界（沿钻入方向的坐标不算）
    e = err("base: box 100 50 20\nh: hole d=5 axis=z through at=(200,10,0)")
    assert "x=200 在零件 x 范围 0…100 之外" in e.message and "y=" not in e.message.split("此时")[0]
    e = err("base: box 100 50 20\nh: hole d=5 dir=(0,0,-1) through at=(50,80,300)")
    assert "y=80 在零件 y 范围 0…50 之外" in e.message and "z=300" not in e.message
