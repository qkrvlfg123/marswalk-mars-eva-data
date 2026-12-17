#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""생체·소모품·격자 모듈의 유닛 테스트.

왜 따로 두는가
--------------
저장소의 다른 검사(`scripts/*_selftest.py`, `--verify`)는 **파이프라인 전체**를 돌려
결과의 방향과 재실행 일치를 봅니다. 그건 통합 검사라서, 식 한 줄이 틀렸을 때 어느 함수가
틀렸는지 가리켜 주지 않습니다. 이 파일은 순수 함수를 **함수 단위로** 봅니다.

중요한 규칙 하나: 기대값을 구현에서 가져오면 아무것도 검증하지 못합니다. Pandolf 식은
아래에 **따로 한 번 더 적어** 두 값을 맞춥니다(`ref_pandolf`). 구현과 이 식 둘 중 하나가
틀어지면 어긋납니다.

표준 라이브러리만 씁니다. CI 는 의존성을 설치하지 않습니다.

실행
  python tests/test_biomodel.py
  python tests/test_biomodel.py --reverse   # 검사가 실제로 무엇을 막는지
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

import biomodel as B                      # noqa: E402
import consumable_rates as C              # noqa: E402
import path_integral as P                 # noqa: E402


def ref_pandolf(mass, load, eta, speed, grade, gravity):
    """Pandolf(1977) 대사율을 이 파일에서 **독립적으로** 다시 적은 것.

        M = 1.5·m + 2.0·(m+L)·(L/m)² + η·(m+L)·(1.5·v² + 0.35·v·G·g)

    `biomodel.pandolf` 와 같은 값을 내야 합니다. 둘을 같은 코드로 만들면 검사가 아니므로
    여기서는 항을 따로 씁니다.
    """
    rest = 1.5 * mass
    carry = 2.0 * (mass + load) * (load / mass) ** 2
    walk = eta * (mass + load) * 1.5 * speed * speed
    climb = eta * (mass + load) * 0.35 * speed * grade * gravity
    return rest + carry + walk + climb


class TestProfile(unittest.TestCase):
    def test_hrmax_is_220_minus_age(self):
        for age in (18, 34, 70):
            self.assertEqual(B.build_profile(age=age)["hrmax_bpm"], 220 - age)

    def test_vo2abs_is_relative_times_mass(self):
        p = B.build_profile(mass=80.0, vo2peak=37.5)
        self.assertAlmostEqual(p["vo2abs_L_min"], 37.5 * 80.0 / 1000.0, places=12)
        self.assertAlmostEqual(p["vo2abs_L_min"], 3.0, places=12)

    def test_height_does_not_enter_metabolic_rate(self):
        """키는 Pandolf 식에 항이 없습니다. 들어가면 문서와 어긋납니다."""
        a = B.build_profile(mass=80.0)
        b = B.build_profile(mass=80.0, height=160)
        c = B.build_profile(mass=80.0, height=200)
        self.assertEqual(B.pandolf(a, 20.0, 1.0, 5.0), B.pandolf(b, 20.0, 1.0, 5.0))
        self.assertEqual(B.pandolf(b, 20.0, 1.0, 5.0), B.pandolf(c, 20.0, 1.0, 5.0))

    def test_bmi_from_height(self):
        self.assertEqual(B.build_profile(mass=80.0, height=180)["bmi"], 24.7)

    def test_warnings_fire_outside_range_and_stay_quiet_inside(self):
        self.assertEqual(B.profile_warnings(B.build_profile()), [])
        self.assertTrue(B.profile_warnings(B.build_profile(mass=20.0)))
        self.assertTrue(B.profile_warnings(B.build_profile(vo2peak=5.0)))
        self.assertTrue(B.profile_warnings(B.build_profile(age=9)))
        self.assertTrue(B.profile_warnings(B.build_profile(mass=200.0, height=170)))

    def test_warnings_do_not_change_the_profile(self):
        p = B.build_profile(mass=20.0)
        before = dict(p)
        B.profile_warnings(p)
        self.assertEqual(p, before)


class TestGrade(unittest.TestCase):
    def test_45_degrees_is_100_percent(self):
        self.assertAlmostEqual(B.grade_pct(45.0), 100.0, places=9)

    def test_zero_and_sign(self):
        self.assertEqual(B.grade_pct(0.0), 0.0)
        self.assertAlmostEqual(B.grade_pct(-10.0), -B.grade_pct(10.0), places=12)

    def test_known_value(self):
        self.assertAlmostEqual(B.grade_pct(30.0), math.tan(math.pi / 6) * 100.0, places=9)


class TestPandolf(unittest.TestCase):
    def test_matches_the_equation_written_out_separately(self):
        for mass, load, eta, speed, grade in (
            (80.0, 20.0, 2.0, 1.0, 0.0),
            (80.0, 20.0, 2.0, 1.0, 10.0),
            (55.0, 0.0, 1.0, 1.4, -5.0),
            (95.0, 68.0, 2.5, 0.8, 20.0),
        ):
            p = B.build_profile(mass=mass, eta=eta)
            self.assertAlmostEqual(
                B.pandolf(p, load, speed, grade),
                ref_pandolf(mass, load, eta, speed, grade, B.GMARS),
                places=9, msg=f"mass={mass} load={load} eta={eta} v={speed} G={grade}")

    def test_hand_computed_default_case(self):
        """80kg·하중 20kg·η2.0·1 m/s·평지 = 120 + 12.5 + 300 = 432.5 W."""
        p = B.build_profile()
        self.assertAlmostEqual(B.pandolf(p, 20.0, 1.0, 0.0), 432.5, places=9)

    def test_gravity_only_scales_the_grade_term(self):
        """평지에서는 중력이 들어가지 않습니다. 식의 구조가 그렇습니다.

        경사 항만 g 를 곱하므로, 평지 대사율은 지구와 화성이 같습니다. 모델의 한계이고
        `docs/1_model_spec_handoff.md` 에 적힌 설계입니다. 식이 바뀌면 이 검사가 어긋납니다.
        """
        p = B.build_profile()
        flat = B.pandolf(p, 20.0, 1.0, 0.0)
        self.assertAlmostEqual(flat, ref_pandolf(80.0, 20.0, 2.0, 1.0, 0.0, 1.0), places=9)
        up = B.pandolf(p, 20.0, 1.0, 10.0)
        earth_up = ref_pandolf(80.0, 20.0, 2.0, 1.0, 10.0, 1.0)
        self.assertLess(up, earth_up, "화성 경사 비용이 지구보다 커졌습니다")

    def test_monotonic_in_grade_load_and_speed(self):
        p = B.build_profile()
        self.assertLess(B.pandolf(p, 20.0, 1.0, 0.0), B.pandolf(p, 20.0, 1.0, 5.0))
        self.assertLess(B.pandolf(p, 20.0, 1.0, 0.0), B.pandolf(p, 30.0, 1.0, 0.0))
        self.assertLess(B.pandolf(p, 20.0, 1.0, 0.0), B.pandolf(p, 20.0, 1.4, 0.0))

    def test_goes_negative_on_steep_descent(self):
        """원식의 알려진 성질. 이 성질이 있어서 metabolic_W 의 바닥이 필요합니다."""
        p = B.build_profile()
        self.assertLess(B.pandolf(p, 20.0, 1.0, -20.0), 0.0)


class TestMetabolicFloor(unittest.TestCase):
    def test_floor_is_the_standing_term(self):
        for mass in (55.0, 80.0, 95.0):
            p = B.build_profile(mass=mass)
            self.assertAlmostEqual(B.metabolic_W(p, 20.0, 1.0, -99.0),
                                   B.STAND_COEF * mass, places=9)

    def test_never_negative(self):
        p = B.build_profile()
        for grade in range(-60, 61, 5):
            self.assertGreater(B.metabolic_W(p, 20.0, 1.0, float(grade)), 0.0)

    def test_equals_raw_equation_above_the_floor(self):
        p = B.build_profile()
        for grade in (-5.0, 0.0, 10.0, 20.0):
            self.assertAlmostEqual(B.metabolic_W(p, 20.0, 1.0, grade),
                                   B.pandolf(p, 20.0, 1.0, grade), places=9)

    def test_floor_binds_exactly_where_the_equation_crosses_it(self):
        p = B.build_profile()
        floor = B.STAND_COEF * 80.0
        lo, hi = -40.0, 0.0
        for _ in range(80):                    # 이분법으로 교차점을 찾습니다
            mid = (lo + hi) / 2
            if B.pandolf(p, 20.0, 1.0, mid) < floor:
                lo = mid
            else:
                hi = mid
        self.assertAlmostEqual(B.metabolic_W(p, 20.0, 1.0, hi + 1e-6), 
                               B.pandolf(p, 20.0, 1.0, hi + 1e-6), places=6)
        self.assertAlmostEqual(B.metabolic_W(p, 20.0, 1.0, lo - 1e-6), floor, places=6)

    def test_monotonic_non_decreasing_in_grade(self):
        p = B.build_profile()
        vals = [B.metabolic_W(p, 20.0, 1.0, float(g)) for g in range(-40, 41, 2)]
        for a, b in zip(vals, vals[1:]):
            self.assertLessEqual(a, b + 1e-9)


class TestStepMetrics(unittest.TestCase):
    def test_oxygen_follows_the_published_conversion(self):
        p = B.build_profile()
        m = B.step_metrics(p, 20.0, 1.0, 0.0)
        self.assertAlmostEqual(m["o2_L_min"], m["metabolic_W"] / B.O2_KJ_PER_L, places=9)

    def test_pct_vo2_is_oxygen_over_capacity(self):
        p = B.build_profile()
        m = B.step_metrics(p, 20.0, 1.0, 0.0)
        self.assertAlmostEqual(m["pctVO2"], m["o2_L_min"] / p["vo2abs_L_min"], places=9)

    def test_sustainable_flips_at_the_aerobic_cap(self):
        p = B.build_profile()
        easy = B.step_metrics(p, 0.0, 0.6, 0.0)
        hard = B.step_metrics(p, 80.0, 1.6, 20.0)
        self.assertLess(easy["pctVO2"], B.AEROBIC_CAP)
        self.assertGreater(hard["pctVO2"], B.AEROBIC_CAP)
        self.assertTrue(easy["sustainable"])
        self.assertFalse(hard["sustainable"])

    def test_uses_slope_in_degrees_not_percent(self):
        """step_metrics 는 도를 받습니다. %를 넘기면 값이 달라야 합니다."""
        p = B.build_profile()
        a = B.step_metrics(p, 20.0, 1.0, 10.0)["metabolic_W"]
        b = B.pandolf(p, 20.0, 1.0, B.grade_pct(10.0))
        self.assertAlmostEqual(a, b, places=9)


class TestConsumables(unittest.TestCase):
    def test_all_four_are_reported(self):
        h = C.hours_by_consumable(930.0)
        self.assertEqual(set(h), {"o2", "fw", "co", "ba"})

    def test_battery_is_time_only(self):
        """배터리는 대사율과 무관합니다: 390 Wh / 48.75 W = 8 h."""
        self.assertAlmostEqual(C.hours_by_consumable(930.0)["ba"], 8.0, places=9)
        self.assertAlmostEqual(C.hours_by_consumable(1600.0)["ba"], 8.0, places=9)

    def test_harder_work_shortens_every_metabolic_consumable(self):
        lo = C.hours_by_consumable(900.0)
        hi = C.hours_by_consumable(1600.0)
        for k in ("o2", "fw", "co"):
            self.assertLess(hi[k], lo[k], f"{k} 가 대사율에 반응하지 않습니다")

    def test_rates_are_positive_and_rise_with_load(self):
        for fn in (C.o2_rate_lb_hr, C.water_rate_lb_hr, C.co2_rate_lb_hr):
            self.assertGreater(fn(930.0), 0.0)
            self.assertGreater(fn(1600.0), fn(930.0), f"{fn.__name__} 가 단조가 아닙니다")

    def test_shared_curve_hits_its_published_anchors(self):
        for btu, hours in C.DUR_CURVE:
            self.assertAlmostEqual(C.shared_curve_hours(btu), hours, places=6)


class TestSegmentLength(unittest.TestCase):
    def test_straight_steps_are_the_cell_pitch(self):
        self.assertAlmostEqual(P.seg_len(0, 1, 160.0, 150.0), 160.0, places=9)
        self.assertAlmostEqual(P.seg_len(1, 0, 160.0, 150.0), 150.0, places=9)

    def test_diagonal_is_the_hypotenuse(self):
        self.assertAlmostEqual(P.seg_len(1, 1, 160.0, 150.0),
                               math.hypot(160.0, 150.0), places=9)

    def test_every_neighbour_offset_is_positive(self):
        for dr, dc in P.NEI:
            self.assertGreater(P.seg_len(dr, dc, 160.0, 150.0), 0.0)

    def test_diagonal_beats_two_straight_steps(self):
        """대각 한 걸음이 직각 두 걸음보다 짧다 — 8방향 격자를 쓰는 이유입니다."""
        d = P.seg_len(1, 1, 160.0, 150.0)
        self.assertLess(d, 160.0 + 150.0)


class TestRepoRules(unittest.TestCase):
    """저장소가 문서에 적어 둔 상수. 조용히 바뀌면 문서와 어긋납니다."""

    def test_constants(self):
        self.assertEqual(P.SLOPE_BLOCK, 25.0)
        self.assertEqual(P.ROCK_COEF, 2.0)
        self.assertEqual(P.RESERVE, 0.15)
        self.assertEqual(B.GMARS, 0.38)
        self.assertEqual(B.O2_KJ_PER_L, 348)
        self.assertEqual(B.STAND_COEF, 1.5)

    def test_eight_distinct_neighbours(self):
        self.assertEqual(len(P.NEI), 8)
        self.assertEqual(len(set(P.NEI)), 8)
        self.assertNotIn((0, 0), P.NEI)


def reverse_check() -> int:
    """반대 방향 시험 — 식을 일부러 틀리게 만들면 이 검사가 잡아내는가."""
    import io
    import contextlib

    def run_quiet():
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(buf):
            res = unittest.TextTestRunner(stream=buf, verbosity=0).run(
                unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
        return res.wasSuccessful()

    print("반대 방향 시험 — 일부러 틀리게 바꾸면 검사가 FAIL 을 내야 합니다")
    print()
    if not run_quiet():
        print("FAIL  바꾸지 않은 상태에서 이미 실패합니다")
        return 1
    print("  바꾸지 않은 상태: 통과")

    caught, missed = 0, []
    orig_pandolf, orig_stand, orig_g = B.pandolf, B.STAND_COEF, B.GMARS

    cases = []

    def bump_pandolf():
        B.pandolf = lambda p, l, s, g=0.0: orig_pandolf(p, l, s, g) + 1.0
        P.pandolf = B.pandolf
    cases.append(("Pandolf 대사율에 +1 W", bump_pandolf))

    def drop_gravity():
        B.GMARS = 1.0
    cases.append(("화성 중력을 1.0 으로", drop_gravity))

    def raise_floor():
        B.STAND_COEF = 3.0
    cases.append(("서 있을 때 대사율 계수를 3.0 으로", raise_floor))

    def break_block():
        P.SLOPE_BLOCK = 30.0
    cases.append(("경사 차단을 30° 로", break_block))

    for name, mutate in cases:
        B.pandolf, B.STAND_COEF, B.GMARS = orig_pandolf, orig_stand, orig_g
        P.pandolf, P.SLOPE_BLOCK = orig_pandolf, 25.0
        mutate()
        if run_quiet():
            missed.append(name)
            print(f"  놓침  {name}")
        else:
            caught += 1
            print(f"  잡음  {name}")

    B.pandolf, B.STAND_COEF, B.GMARS = orig_pandolf, orig_stand, orig_g
    P.pandolf, P.SLOPE_BLOCK = orig_pandolf, 25.0
    print()
    print(f"변경 {len(cases)}건 중 {caught}건 탐지")
    if missed:
        print("FAIL  놓친 변경이 있습니다. 그만큼은 이 검사가 보장하지 않습니다:")
        for m in missed:
            print(f"  - {m}")
        return 1
    print("PASS  전부 탐지")
    return 0


if __name__ == "__main__":
    if "--reverse" in sys.argv:
        raise SystemExit(reverse_check())
    raise SystemExit(0 if unittest.main(exit=False, verbosity=2).result.wasSuccessful() else 1)
