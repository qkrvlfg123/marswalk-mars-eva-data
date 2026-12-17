#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""개인 프로필을 격자까지 연결 — "이 사람이 갈 수 있는 칸".

왜
--
`sortie_radius.py` 의 복귀 반경은 소모품 네 개(산소·냉각수·CO2·배터리)만 제약으로
봅니다. 소모품은 수트가 정하는 값이라 사람이 바뀌어도 거의 그대로입니다. 그래서 체력이
모자란 대원에게도 먼 칸을 열어 주게 됩니다.

사람 쪽 제약은 둘입니다.
  · 유산소 능력 — 그 칸의 경사를 그 하중·속도로 걸을 때 %VO2 가 1.0 을 넘으면
    애초에 지속할 수 없습니다. 거리와 무관하게 잠깁니다.
  · 복귀 거리   — 소모품 기준 왕복 반경. 체중이 바뀌면 보행 대사율이 바뀌어
    소모율이 바뀌므로 이쪽도 사람에 따라 움직입니다.

칸은 두 제약을 모두 통과할 때만 도달 가능합니다.

단순화 (명시)
-------------
복귀 반경은 평지 보행 대사율로 계산합니다. 칸별 경사는 유산소 한계 판정에만 쓰고,
경로를 따라 경사를 적분하지 않습니다. 실제 왕복은 오르내림이 섞이므로 반경은
낙관적인 값입니다. 경로 적분은 A* 비용에 이미 경사 가중이 들어가 있는 `build_grid.py`
쪽 일이고, 여기서는 "사람 제약이 칸 수를 얼마나 바꾸는가"만 봅니다.

실행
----
  python scripts/personal_grid.py                                  # 기본 프로필
  python scripts/personal_grid.py --mass 55 --age 28 --vo2peak 42  # 개인 맞춤
  python scripts/personal_grid.py --compare                        # 프로필 비교 표
  python scripts/personal_grid.py --verify                         # 검증·반대 방향 시험
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from biomodel import (AEROBIC_CAP, DEF_AGE, DEF_ETA, DEF_MASS,  # noqa: E402
                      DEF_VO2PEAK, build_profile, profile_warnings, step_metrics)
from gridgeo import load_lattice  # noqa: E402
from sortie_radius import NAMES, radius_m  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

DEF_LOAD, DEF_SPEED, DEF_STATION = 20.0, 1.0, 180.0


def load_cells():
    """격자 칸 목록. 거리는 **기지로부터의 거리**(`base_m`)를 씁니다.

    `rover_m` 은 최근접 퍼서비어런스 웨이포인트 거리여서 복귀 판정에 쓸 값이
    아닙니다(docs/15_path_integral.md). 격자 좌표에서 직접 구한 `base_m` 을 씁니다.
    """
    cells, _, _, _, _ = load_lattice()
    return [{"base_m": c["base_m"], "slope_deg": c["slope_deg"],
             "score": c["score"], "comm": c["comm"]} for c in cells]


def reachable(cells, prof, load, speed, station_min):
    """칸마다 두 제약을 적용합니다. 반환: 통계 묶음."""
    r, bind, _ = radius_m(prof, load, speed, station_min)
    ok, lock_aero, lock_dist, lock_both = [], 0, 0, 0
    worst_ok_slope = 0.0
    for c in cells:
        m = step_metrics(prof, load, speed, c["slope_deg"])
        a_fail = not m["sustainable"]
        d_fail = c["base_m"] > r
        if a_fail and d_fail:
            lock_both += 1
        elif a_fail:
            lock_aero += 1
        elif d_fail:
            lock_dist += 1
        else:
            ok.append(c)
            worst_ok_slope = max(worst_ok_slope, c["slope_deg"])
    flat = step_metrics(prof, load, speed, 0.0)
    return {"radius_m": r, "bind": bind, "n": len(cells), "ok": len(ok),
            "lock_aero": lock_aero, "lock_dist": lock_dist, "lock_both": lock_both,
            "ok_cells": ok, "worst_ok_slope": worst_ok_slope,
            "flat_pctVO2": flat["pctVO2"], "flat_W": flat["metabolic_W"]}


def show(prof, st, load, speed, station_min):
    print(f"프로필  체중 {prof['mass_kg']:.0f} kg · {prof['age_yr']}세 · "
          f"VO2peak {prof['vo2peak_ml_kg_min']} (VO2abs {prof['vo2abs_L_min']:.2f} L/min) · "
          f"지형계수 {prof['eta_terrain']}"
          + (f" · BMI {prof['bmi']}" if "bmi" in prof else ""))
    print(f"조건    하중 {load:.0f} kg · 속도 {speed} m/s · 목적지 작업 {station_min:.0f}분")
    print(f"평지    대사율 {st['flat_W']:.0f} W · %VO2 {st['flat_pctVO2']:.2f}")
    print(f"복귀    반경 {st['radius_m']:.0f} m · 제약 {NAMES.get(st['bind'], st['bind'])}")
    print()
    print(f"격자 {st['n']:,}칸 가운데 **도달 가능 {st['ok']:,}칸 ({st['ok']/st['n']*100:.1f}%)**")
    print(f"  유산소 한계로만 잠김 : {st['lock_aero']:>5,}칸")
    print(f"  복귀 거리로만 잠김   : {st['lock_dist']:>5,}칸")
    print(f"  둘 다 걸림           : {st['lock_both']:>5,}칸")
    if st["ok"]:
        print(f"  도달 가능한 칸의 최대 경사 : {st['worst_ok_slope']:.1f}°")
        sc = [c["score"] for c in st["ok_cells"] if c["score"] is not None]
        if sc:
            print(f"  도달 가능한 칸의 생명점수 : 최대 {max(sc):.1f} · 중앙값 "
                  f"{sorted(sc)[len(sc)//2]:.1f}")


PROFILES = [("기본 80kg·34세·VO2peak 37.5", {}),
            ("55kg·28세·VO2peak 42", dict(mass=55, age=28, vo2peak=42)),
            ("95kg·45세·VO2peak 30", dict(mass=95, age=45, vo2peak=30)),
            ("기본, 지형계수 2.5", dict(eta=2.5))]


def compare(cells, load, speed, station_min):
    print(f"하중 {load:.0f} kg · 속도 {speed} m/s · 작업 {station_min:.0f}분, 격자 {len(cells):,}칸\n")
    print(f"{'프로필':<28}{'평지 %VO2':>10}{'반경(m)':>9}{'제약':>8}"
          f"{'도달 칸':>9}{'비율':>8}{'유산소잠김':>11}")
    print("-" * 84)
    rows = []
    for lab, kw in PROFILES:
        prof = build_profile(**kw)
        st = reachable(cells, prof, load, speed, station_min)
        rows.append((lab, prof, st))
        print(f"{lab:<28}{st['flat_pctVO2']:>10.2f}{st['radius_m']:>9.0f}"
              f"{NAMES.get(st['bind'], st['bind']):>8}{st['ok']:>8,}칸"
              f"{st['ok']/st['n']*100:>7.1f}%{st['lock_aero']+st['lock_both']:>10,}칸")
    return rows


def verify(cells, load, speed, station_min):
    fails = []
    print(f"격자 {len(cells):,}칸 · 하중 {load:.0f} kg · 속도 {speed} m/s · 작업 {station_min:.0f}분\n")

    print("[1] 기본 프로필이 sortie_radius 와 같은 반경·같은 거리 잠김을 내는가")
    base = build_profile()
    st = reachable(cells, base, load, speed, station_min)
    r2, bind2, _ = radius_m(base, load, speed, station_min)
    dist_only = sum(1 for c in cells if c["base_m"] > r2)
    same_r = abs(st["radius_m"] - r2) < 1e-9
    same_n = (st["lock_dist"] + st["lock_both"]) == dist_only
    print(f"    반경 {st['radius_m']:.0f} m / {r2:.0f} m → {'일치' if same_r else '불일치'}")
    print(f"    거리로 잠기는 칸 {st['lock_dist'] + st['lock_both']:,} / {dist_only:,} → "
          f"{'일치' if same_n else '불일치'}")
    if not (same_r and same_n):
        fails.append("기본 프로필이 sortie_radius 와 어긋납니다")

    print()
    print("[2] 유산소 한계로 잠긴 칸은 모두 경사가 임계 이상인가")
    thr = None
    for s10 in range(0, 901):
        if not step_metrics(base, load, speed, s10 / 10.0)["sustainable"]:
            thr = s10 / 10.0
            break
    if thr is None:
        print("    기본 프로필은 90° 까지 지속 가능 — 유산소 제약이 걸리지 않습니다")
    else:
        bad = [c for c in cells
               if not step_metrics(base, load, speed, c["slope_deg"])["sustainable"]
               and c["slope_deg"] < thr]
        print(f"    임계 경사 {thr:.1f}° · 임계 미만인데 잠긴 칸 {len(bad)}개 → "
              f"{'PASS' if not bad else 'FAIL'}")
        if bad:
            fails.append("유산소 잠김이 경사 임계와 어긋납니다")

    print()
    print("[3] 단조성 — 체력이 낮으면 도달 칸이 줄어야 합니다")
    seq = [("VO2peak 45", 45), ("VO2peak 37.5", 37.5), ("VO2peak 30", 30), ("VO2peak 25", 25)]
    prev, mono = None, True
    for lab, v in seq:
        s = reachable(cells, build_profile(vo2peak=v), load, speed, station_min)
        print(f"    {lab:<14} 도달 {s['ok']:>6,}칸  (평지 %VO2 {s['flat_pctVO2']:.2f})")
        if prev is not None and s["ok"] > prev:
            mono = False
        prev = s["ok"]
    print(f"    단조 감소 → {'PASS' if mono else 'FAIL'}")
    if not mono:
        fails.append("체력을 낮췄는데 도달 칸이 늘었습니다")

    print()
    print("[4] 단조성 — 하중이 늘면 도달 칸이 줄어야 합니다")
    prev, mono = None, True
    for l in (10.0, 20.0, 30.0, 40.0):
        s = reachable(cells, base, l, speed, station_min)
        print(f"    하중 {l:>4.0f} kg      도달 {s['ok']:>6,}칸  (반경 {s['radius_m']:>6.0f} m)")
        if prev is not None and s["ok"] > prev:
            mono = False
        prev = s["ok"]
    print(f"    단조 감소 → {'PASS' if mono else 'FAIL'}")
    if not mono:
        fails.append("하중을 늘렸는데 도달 칸이 늘었습니다")

    print()
    print("[5] 반대 방향 시험 — 프로필을 바꿨는데 결과가 같으면 연결되지 않은 것입니다")
    outs = []
    for lab, kw in PROFILES:
        s = reachable(cells, build_profile(**kw), load, speed, station_min)
        outs.append((lab, s["ok"], s["radius_m"]))
        print(f"    {lab:<28} 도달 {s['ok']:>6,}칸 · 반경 {s['radius_m']:>6.0f} m")
    if len({o[1] for o in outs}) == 1:
        fails.append("프로필을 바꿨는데 도달 칸이 모두 같습니다. 격자에 연결되지 않았습니다")
    if len({round(o[2], 3) for o in outs}) == 1:
        fails.append("프로필을 바꿨는데 반경이 모두 같습니다. 반경에 연결되지 않았습니다")
    print(f"    서로 다른 도달 칸 수 {len({o[1] for o in outs})}가지 · "
          f"서로 다른 반경 {len({round(o[2], 3) for o in outs})}가지 → "
          f"{'PASS' if len({o[1] for o in outs}) > 1 else 'FAIL'}")

    print()
    print("[6] 키는 결과를 바꾸지 않아야 합니다 (Pandolf 식에 항이 없습니다)")
    a = reachable(cells, build_profile(mass=70, height=160), load, speed, station_min)
    b = reachable(cells, build_profile(mass=70, height=190), load, speed, station_min)
    same = a["ok"] == b["ok"] and abs(a["radius_m"] - b["radius_m"]) < 1e-9
    print(f"    키 160cm 도달 {a['ok']:,}칸 · 키 190cm 도달 {b['ok']:,}칸 → "
          f"{'PASS' if same else 'FAIL'}")
    if not same:
        fails.append("키가 결과를 바꿨습니다. 모델에 들어가면 안 되는 값이 들어갔습니다")

    print()
    if fails:
        for f in fails:
            print(f"FAIL  {f}")
        return 1
    print("모두 PASS — 개인 프로필이 반경과 격자 판정에 연결되어 있고, 방향도 맞습니다.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="개인 프로필로 도달 가능한 격자 칸을 셉니다")
    ap.add_argument("--mass", type=float, default=DEF_MASS)
    ap.add_argument("--vo2peak", type=float, default=DEF_VO2PEAK)
    ap.add_argument("--age", type=int, default=DEF_AGE)
    ap.add_argument("--eta", type=float, default=DEF_ETA)
    ap.add_argument("--height", type=float, default=None, help="BMI 점검·기록용")
    ap.add_argument("--load", type=float, default=DEF_LOAD, help="하중 kg")
    ap.add_argument("--speed", type=float, default=DEF_SPEED, help="보행 속도 m/s")
    ap.add_argument("--station-min", type=float, default=DEF_STATION, help="목적지 작업 시간(분)")
    ap.add_argument("--compare", action="store_true", help="프로필 비교 표")
    ap.add_argument("--verify", action="store_true", help="검증·반대 방향 시험")
    a = ap.parse_args()

    cells = load_cells()
    if a.verify:
        return verify(cells, a.load, a.speed, a.station_min)
    if a.compare:
        compare(cells, a.load, a.speed, a.station_min)
        return 0
    prof = build_profile(a.mass, a.vo2peak, a.age, a.eta, a.height)
    for w in profile_warnings(prof):
        print(f"  [경고] {w}")
    st = reachable(cells, prof, a.load, a.speed, a.station_min)
    show(prof, st, a.load, a.speed, a.station_min)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
