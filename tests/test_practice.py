"""Check pointing trials without a camera, capture window or cursor."""

from dataclasses import replace

import pytest

from ambient.desktop.mapping import PAIR_SPACING, Accuracy, Screen
from ambient.desktop.practice import FEEDBACK_MS, OUTCOMES, Practice, Target
from ambient.desktop.tracking import Point

SCREEN = Screen("portrait", -1081, 155, 1081, 1921)
PRECISE = Accuracy(40, 100, 5, 5, 60, 70, 15)
WINDOW = replace(PRECISE, p90=230)


def aim(run, x=None, y=None, **kw):
    target = run.target
    p = Point(
        run.start_ms + 400,
        run.screen,
        target.x if x is None else x,
        target.y if y is None else y,
        60,
        70,
        1,
        True,
        True,
        "",
    )
    return replace(p, **kw)


def advance(run):
    assert run.feedback
    assert not run.tick(run.feedback_until - 1)
    assert run.tick(run.feedback_until)
    assert not run.feedback


def test_matched_positions_alternate_first_method_and_have_visible_neighbors():
    run = Practice(SCREEN, PRECISE, 50)
    assert len(run.targets) == 12
    first = run.targets[:6]
    assert sum(t.method == "Direct" for t in first) == 3
    for t, other in zip(first, run.targets[6:]):
        assert t.method != other.method
        assert t == replace(other, method=t.method)
        assert len(list(t.squares())) == 9
        for left, top, goal in t.squares():
            assert SCREEN.contains(left, top)
            assert SCREEN.contains(left + t.size - 1, top + t.size - 1)
            assert t.score(left, top) == ("hit" if goal else "neighbor")
            assert t.score(left + t.size, top + t.size - 1) == "miss"


def test_edges_and_empty_gaps_are_scored_at_the_pointer_pixel():
    t = Target(-50, 82, 24, "Direct")
    assert t.score(-62, 70) == t.score(-39, 93) == "hit"
    assert t.score(-38, 82) == t.score(-31, 82) == "miss"
    assert t.score(-30, 82) == "neighbor"
    run = Practice(SCREEN, PRECISE, 0)
    x = run.target.x + run.target.size / 2 - 0.2
    run.act(500, "point", aim(run, x))
    assert run.attempts[-1].outcome == "miss"
    assert run.view()["landing"][0] == round(x) - SCREEN.x


@pytest.mark.parametrize("check", [PRECISE, WINDOW])
def test_nearby_trials_switch_cells_without_moving_the_grid(check):
    run = Practice(SCREEN, check, 0)
    moves = []
    for a, b in zip(run.targets, run.targets[1:]):
        if not b.switched:
            continue
        assert not a.switched and a.method == b.method
        assert [s[:2] for s in a.squares()] == [s[:2] for s in b.squares()]
        assert a.score(b.x, b.y) == b.score(a.x, a.y) == "neighbor"
        moves.append((b.x - a.x, b.y - a.y))
    methods = 1 if check == WINDOW else 2
    assert sorted(moves) == sorted([(0, -32), (PAIR_SPACING, 0)] * methods)


def test_pair_needs_both_hits_and_staying_on_the_old_cell_counts_as_a_neighbor():
    run = Practice(SCREEN, PRECISE, 0)
    while not run.finished:
        now = run.start_ms + 500
        if run.target.method == "Lens":
            run.act(now, "skip", None)
        else:
            point = aim(run)
            if run.target.switched and run.target.size == 44:
                point = replace(point, x=point.x - PAIR_SPACING)
            run.act(now, "point", point)
        advance(run)
    direct, lens = run.report()
    assert direct["pairs"] == lens["pairs"] == 2
    assert direct["neighbor"] == direct["pair_hits"] == 1
    assert lens["skip"] == 6 and lens["pair_hits"] == 0


def test_window_grade_allows_lens_only_and_preview_grade_cannot_practice():
    with pytest.raises(ValueError, match="calibration"):
        Practice(SCREEN, replace(PRECISE, hits=4), 0)
    run = Practice(SCREEN, WINDOW, 0)
    assert len(run.targets) == 6
    assert all(t.method == "Lens" for t in run.targets)
    assert not run.act(100, "point", aim(run))
    assert run.act(500, "lens", aim(run, precise=False, rx=170))
    assert run.view()["zoom"] == 2
    assert run.act(1100, "lens", aim(run, *SCREEN.point(0.5, 0.5), precise=False))
    assert run.view()["zoom"] == 8
    assert run.act(1500, "lens", None)  # step back without aiming again
    assert run.view()["zoom"] == 2
    assert run.act(2300, "point", aim(run, *SCREEN.point(0.5, 0.5), precise=False))
    assert run.attempts[0].outcome == "hit"
    assert run.attempts[0].elapsed == 2300


@pytest.mark.parametrize("screen", [SCREEN, Screen("laptop", 0, 0, 1366, 768)])
def test_full_round_reuses_the_lens_projection_and_discards_raw_landings(screen):
    run = Practice(screen, PRECISE, 100)
    for i in range(12):
        assert run.view()["number"] == i + 1
        t = run.target
        now = run.start_ms + 400
        if t.method == "Lens":
            for _ in range(2):
                assert run.act(now, "lens", aim(run, t.x + 14, t.y - 12))
                now += 500
            view = run.view()
            assert view["zoom"] == 16
            goal = next(s for s in view["squares"] if s["goal"])
            x, y = screen.point(
                (goal["x"] + t.size / 2 - view["left"]) / view["width"],
                (goal["y"] + t.size / 2 - view["top"]) / view["height"],
            )
            point = aim(run, x, y)
        else:
            point = aim(run)
            assert not run.act(now, "lens", point)
        assert run.act(now, "point", point)
        assert not run.act(now + 1, "point", point)
        assert run.view()["hit"]
        assert run.landing == (t.x, t.y)
        assert run.feedback_until == now + FEEDBACK_MS
        advance(run)
    assert run.finished
    assert not run.act(now + 2000, "point", point)
    direct, lens = run.report()
    for row in direct, lens:
        assert row["total"] == row["hit"] == row["placed"] == 6
        assert row["pair_hits"] == row["pairs"] == 2
        assert row["error"] == 0
        assert [s["hit"] for s in row["sizes"]] == [3, 3]
        assert "landing" not in row and "target" not in row
    assert direct["ms"] == 400
    assert lens["ms"] == 1400
    assert lens["second_zoom"] == 6


def test_no_point_wrong_screen_timeout_skip_and_lost_crop_are_not_ordinary_misses():
    run = Practice(SCREEN, WINDOW, 0)
    with pytest.raises(ValueError, match="Finish"):
        run.report()
    assert run.act(450, "lens", None)
    advance(run)
    assert run.act(
        run.start_ms + 450, "lens", aim(run, screen=replace(SCREEN, name="other"))
    )
    advance(run)
    run.act(run.start_ms + 450, "lens", aim(run))
    assert not run.tick(run.lens_until)
    assert run.act(run.lens_until + 1, "point", aim(run))
    advance(run)
    run.act(run.start_ms + 450, "lens", aim(run, *SCREEN.point(0.05, 0.12)))
    assert run.view()["outside"]
    run.act(run.start_ms + 900, "skip", None)
    advance(run)
    run.act(run.start_ms + 500, "skip", None)
    advance(run)
    run.act(run.start_ms + 500, "lens", aim(run, progress=0.8))
    advance(run)
    (row,) = run.report()
    assert row["placed"] == row["miss"] == 0
    assert row["error"] is None and row["ms"] is None
    assert row["total"] == sum(row[k] for k in OUTCOMES) == 6
    assert row["withheld"] == 2
    assert row["other"] == row["skip"] == row["lost"] == row["timeout"] == 1
