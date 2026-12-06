#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""경로 적분 복귀 판정 — 평지 가정을 버리고 실제 경로의 경사를 따라 적분한다.

왜
--
`personal_grid.py` 의 복귀 반경은 **평지 보행 대사율**로 계산한다. 칸별 경사는
유산소 한계 판정에만 쓰고 경로를 따라 적분하지 않으므로, 반경은 낙관적인 값이다.
오르막이 섞인 실제 경로는 같은 거리에서 소모품을 더 쓴다. 여기서 그 차이를 센다.

하는 일
-------
1. 격자(62×62, 160 m)에서 기지 칸을 찾아 8방향 인접 그래프를 만든다.
2. 간선 비용 = 그 구간을 걷는 **대사 에너지**. 경사는 두 칸 평균, 암석 피복은
   저장소가 정한 규칙 `×(1 + 2·rock)` 을 그대로 쓴다. 경사 25° 초과는 통행 차단.
3. 기지에서 모든 칸으로 Dijkstra 를 돌려 **최소 에너지 경로**를 얻는다.
4. 그 경로를 왕복하며 소모품 네 개의 소비 분율을 구간마다 누적하고, 목적지 작업
   시간 소비를 더해 예비분 15% 를 남기는지 본다.
5. 경로 구간의 최대 %VO2 로 유산소 가능 여부를 함께 본다.

설계 판단 (명시)
----------------
· **경로는 에너지 최소로 고른다.** 제약 소모품은 사람·조건에 따라 바뀌므로 네 개를
  동시에 최소화하는 경로는 정의되지 않는다. 물리적 동인인 대사 에너지를 목적함수로
  두고, 네 소모품은 그 경로 위에서 사후 평가한다.
· **경사는 부호가 없다.** 격자가 담은 `slope_deg` 는 칸 평균 경사의 크기이고
  고도가 없어 방향(오르막·내리막)을 모른다(DEM 원본은 86MB 로 저장소에서 제외).
  그래서 가는 길·오는 길 모두 같은 크기의 경사로 계산한다. **실제보다 보수적이다** —
  왕복 한쪽은 내리막이라 덜 든다. 평지 가정과 반대 방향의 치우침이므로, 둘을 같이
  보면 참값이 그 사이에 있다.
· **왕복은 같은 경로로 돌아온다고 본다.**

실행
----
  python scripts/path_integral.py                 # 기본 프로필
  python scripts/path_integral.py --compare       # 평지 가정과 경로 적분 비교
  python scripts/path_integral.py --profiles      # 프로필별 경로 적분
  python scripts/path_integral.py --verify        # 검증·반대 방향 시험
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from biomodel import (AEROBIC_CAP, DEF_AGE, DEF_ETA, DEF_MASS,  # noqa: E402
                      DEF_VO2PEAK, build_profile, grade_pct, pandolf,
                      profile_warnings, step_metrics)
from consumable_rates import NAMES, NOMINAL_BTU, hours_by_consumable  # noqa: E402
from gridgeo import load_lattice  # noqa: E402
from personal_grid import reachable as flat_reachable  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

MARS_R = 3396190.0
W_TO_BTU = 3.412
RESERVE = 0.15          # sortie_radius.py 와 같은 값
SLOPE_BLOCK = 25.0      # 저장소 규칙: 25° 초과 통행 차단
ROCK_COEF = 2.0         # 저장소 규칙: 간선비용 ×(1 + 2·rock)
DEF_LOAD, DEF_SPEED, DEF_STATION = 20.0, 1.0, 180.0

PROFILES = [("기본 80kg·34세·VO2peak 37.5", {}),
            ("55kg·28세·VO2peak 42", dict(mass=55, age=28, vo2peak=42)),
            ("95kg·45세·VO2peak 30", dict(mass=95, age=45, vo2peak=30)),
            ("기본, 지형계수 2.5", dict(eta=2.5))]


# ───────────────────────── 격자 → 그래프 ─────────────────────────
NEI = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def seg_len(dr, dc, dx, dy):
    return math.hypot(dc * dx, dr * dy)


def dijkstra(cells, idx, base, dx, dy, prof, load, speed):
    """기지에서 모든 칸으로 최소 **대사 에너지** 경로. 경로 위 지표를 함께 누적한다.

    누적하는 것
      energy_Wh  : 대사 에너지 (목적함수)
      frac[k]     : 소모품 k 의 소비 분율 (편도)
      max_pct     : 경로 구간의 최대 %VO2
      dist_m      : 경로 길이
    """
    n = len(cells)
    INF = float("inf")
    best = [INF] * n
    acc = [None] * n
    prev = [-1] * n
    passable = [c["slope_deg"] <= SLOPE_BLOCK for c in cells]
    base_m = step_metrics(prof, load, speed, cells[base]["slope_deg"])
    best[base] = 0.0
    acc[base] = {"frac": {"o2": 0.0, "fw": 0.0, "co": 0.0, "ba": 0.0},
                 "max_pct": base_m["pctVO2"], "dist_m": 0.0, "max_slope": cells[base]["slope_deg"]}
    pq = [(0.0, base)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > best[u] + 1e-12:
            continue
        cu = cells[u]
        for dr, dc in NEI:
            key = (cu["row"] + dr, cu["col"] + dc)
            v = idx.get(key)
            if v is None or not passable[v]:
                continue
            cv = cells[v]
            L = seg_len(dr, dc, dx, dy)
            slope = 0.5 * (cu["slope_deg"] + cv["slope_deg"])
            rock = 0.5 * (cu["rock"] + cv["rock"])
            mw = pandolf(prof, load, speed, grade_pct(slope)) * (1.0 + ROCK_COEF * rock)
            t_hr = (L / speed) / 3600.0
            e = mw * t_hr                      # W·hr
            nd = d + e
            if nd < best[v] - 1e-12:
                best[v] = nd
                prev[v] = u
                h = hours_by_consumable(mw * W_TO_BTU)
                a = acc[u]
                o2 = cv["slope_deg"]
                pct = (mw / 348.0) / prof["vo2abs_L_min"]
                acc[v] = {"frac": {k: a["frac"][k] + t_hr / h[k] for k in a["frac"]},
                          "max_pct": max(a["max_pct"], pct),
                          "dist_m": a["dist_m"] + L,
                          "max_slope": max(a["max_slope"], o2)}
                heapq.heappush(pq, (nd, v))
    return best, acc, prev


def judge(cells, acc, best, prof, station_min):
    """왕복 + 작업 시간이 예비분을 남기는지 칸마다 본다."""
    h_st = hours_by_consumable(NOMINAL_BTU)
    st_frac = {k: (station_min / 60.0) / h_st[k] for k in h_st}
    limit = 1.0 - RESERVE
    ok, lock_aero, lock_cons, lock_both, blocked = [], 0, 0, 0, 0
    binds = {}
    for i, c in enumerate(cells):
        if acc[i] is None or best[i] == float("inf"):
            blocked += 1
            continue
        a = acc[i]
        use = {k: 2.0 * a["frac"][k] + st_frac[k] for k in st_frac}   # 왕복 + 작업
        worst = max(use, key=use.get)
        c_fail = use[worst] > limit
        a_fail = a["max_pct"] > AEROBIC_CAP
        if a_fail and c_fail:
            lock_both += 1
        elif a_fail:
            lock_aero += 1
        elif c_fail:
            lock_cons += 1
            binds[worst] = binds.get(worst, 0) + 1
        else:
            ok.append((i, a, use))
    return {"n": len(cells), "ok": len(ok), "lock_aero": lock_aero,
            "lock_cons": lock_cons, "lock_both": lock_both, "blocked": blocked,
            "ok_list": ok, "binds": binds, "st_frac": st_frac}


def run(prof, load, speed, station_min, lat=None):
    cells, idx, base, dx, dy = lat or load_lattice()
    best, acc, _ = dijkstra(cells, idx, base, dx, dy, prof, load, speed)
    r = judge(cells, acc, best, prof, station_min)
    r["cells"] = cells
    r["acc"] = acc
    return r


# ───────────────────────────── 출력 ─────────────────────────────
def show(prof, r, load, speed, station_min):
    print(f"프로필  체중 {prof['mass_kg']:.0f} kg · {prof['age_yr']}세 · "
          f"VO2peak {prof['vo2peak_ml_kg_min']} · 지형계수 {prof['eta_terrain']}")
    print(f"조건    하중 {load:.0f} kg · 속도 {speed} m/s · 목적지 작업 {station_min:.0f}분 · "
          f"예비분 {RESERVE*100:.0f}%")
    print(f"규칙    경사 {SLOPE_BLOCK:.0f}° 초과 통행 차단 · 간선비용 ×(1+{ROCK_COEF:.0f}·rock)")
    print()
    print(f"격자 {r['n']:,}칸 가운데 **도달 가능 {r['ok']:,}칸 ({r['ok']/r['n']*100:.1f}%)**")
    print(f"  경로가 끊겨 도달 불가 : {r['blocked']:>5,}칸  (경사 차단으로 둘러싸임)")
    print(f"  유산소 한계로만 잠김  : {r['lock_aero']:>5,}칸")
    print(f"  소모품으로만 잠김     : {r['lock_cons']:>5,}칸"
          + ("  제약 " + ", ".join(f"{NAMES[k]} {v:,}" for k, v in
                                   sorted(r["binds"].items(), key=lambda x: -x[1])) if r["binds"] else ""))
    print(f"  둘 다 걸림            : {r['lock_both']:>5,}칸")
    if r["ok_list"]:
        ds = [a["dist_m"] for _, a, _ in r["ok_list"]]
        sl = [a["max_slope"] for _, a, _ in r["ok_list"]]
        print(f"  도달 가능 칸의 경로 길이 : 최대 {max(ds):,.0f} m · 중앙값 {sorted(ds)[len(ds)//2]:,.0f} m")
        print(f"  도달 가능 칸이 지나는 최대 경사 : {max(sl):.1f}°")


def compare_flat(load, speed, station_min):
    """평지 가정(personal_grid) 대 경로 적분."""
    lat = load_lattice()
    cells = lat[0]
    flat_cells = [{"base_m": c["base_m"], "slope_deg": c["slope_deg"],
                   "score": c["score"], "comm": c["comm"]} for c in cells]
    print(f"하중 {load:.0f} kg · 속도 {speed} m/s · 작업 {station_min:.0f}분 · 격자 {len(cells):,}칸\n")
    print(f"{'프로필':<28}{'평지 가정':>11}{'경로 적분':>11}{'차이':>10}{'차이%p':>9}")
    print("-" * 70)
    rows = []
    for labl, kw in PROFILES:
        prof = build_profile(**kw)
        f = flat_reachable(flat_cells, prof, load, speed, station_min)
        p = run(prof, load, speed, station_min, lat)
        d = p["ok"] - f["ok"]
        rows.append((labl, f["ok"], p["ok"]))
        print(f"{labl:<28}{f['ok']:>9,}칸{p['ok']:>9,}칸{d:>+9,}칸"
              f"{(p['ok']-f['ok'])/len(cells)*100:>+8.1f}")
    print()
    print("평지 가정은 오르막 비용을 빼고 재므로 더 많은 칸을 열어 준다.")
    print("경로 적분은 경사 크기를 왕복 양쪽에 물리므로 보수적이다. 참값은 둘 사이에 있다.")
    return rows


def profiles_table(load, speed, station_min):
    lat = load_lattice()
    print(f"하중 {load:.0f} kg · 속도 {speed} m/s · 작업 {station_min:.0f}분, 격자 {len(lat[0]):,}칸\n")
    print(f"{'프로필':<28}{'도달 칸':>10}{'비율':>8}{'경로차단':>10}{'유산소':>9}{'소모품':>9}")
    print("-" * 76)
    out = []
    for labl, kw in PROFILES:
        r = run(build_profile(**kw), load, speed, station_min, lat)
        out.append((labl, r))
        print(f"{labl:<28}{r['ok']:>8,}칸{r['ok']/r['n']*100:>7.1f}%"
              f"{r['blocked']:>8,}칸{r['lock_aero']+r['lock_both']:>7,}칸{r['lock_cons']:>7,}칸")
    return out


# ───────────────────────────── 검증 ─────────────────────────────
def verify(load, speed, station_min):
    fails = []
    lat = load_lattice()
    cells, idx, base, dx, dy = lat
    print(f"격자 {len(cells):,}칸 · 기지 칸 행{cells[base]['row']}·열{cells[base]['col']} · "
          f"칸 크기 {dx:.0f}×{dy:.0f} m\n")

    print("[1] 격자가 정규 격자로 복원됐는가")
    rows = len({c['row'] for c in cells}); cols = len({c['col'] for c in cells})
    print(f"    {rows}행 × {cols}열 = {rows*cols:,} 자리에 {len(cells):,}칸 "
          f"→ {'PASS' if rows*cols >= len(cells) else 'FAIL'}")
    if rows * cols < len(cells):
        fails.append("격자 복원 실패 — 같은 자리에 두 칸이 들어갔다")

    print()
    print("[2] 경로 길이가 직선 거리보다 짧지 않은가 (삼각부등식)")
    base_c = cells[base]
    _, acc, _ = dijkstra(cells, idx, base, dx, dy, build_profile(), load, speed)
    bad = 0
    for i, c in enumerate(cells):
        if acc[i] is None:
            continue
        straight = math.hypot((c["col"] - base_c["col"]) * dx, (c["row"] - base_c["row"]) * dy)
        if acc[i]["dist_m"] < straight - 1e-6:
            bad += 1
    print(f"    직선보다 짧은 경로 {bad}개 → {'PASS' if bad == 0 else 'FAIL'}")
    if bad:
        fails.append("경로가 직선보다 짧다 — 간선 길이 계산이 틀렸다")

    print()
    print("[3] 경로 적분이 평지 가정보다 보수적인가 (같은 프로필)")
    flat_cells = [{"base_m": c["base_m"], "slope_deg": c["slope_deg"],
                   "score": c["score"], "comm": c["comm"]} for c in cells]
    prof = build_profile()
    f = flat_reachable(flat_cells, prof, load, speed, station_min)
    p = run(prof, load, speed, station_min, lat)
    print(f"    평지 가정 {f['ok']:,}칸 · 경로 적분 {p['ok']:,}칸 → "
          f"{'PASS' if p['ok'] <= f['ok'] else 'FAIL'}")
    if p["ok"] > f["ok"]:
        fails.append("경로 적분이 평지 가정보다 많은 칸을 열었다 — 적분이 비용을 빼먹었다")

    print()
    print("[4] 단조성 — 하중이 늘면 도달 칸이 줄어야 한다")
    prev, mono = None, True
    for l in (10.0, 20.0, 30.0, 40.0):
        r = run(prof, l, speed, station_min, lat)
        print(f"    하중 {l:>4.0f} kg   도달 {r['ok']:>6,}칸")
        if prev is not None and r["ok"] > prev:
            mono = False
        prev = r["ok"]
    print(f"    단조 감소 → {'PASS' if mono else 'FAIL'}")
    if not mono:
        fails.append("하중을 늘렸는데 도달 칸이 늘었다")

    print()
    print("[5] 단조성 — 작업 시간이 늘면 도달 칸이 줄어야 한다")
    prev, mono = None, True
    for st in (0.0, 120.0, 180.0, 300.0):
        r = run(prof, load, speed, st, lat)
        print(f"    작업 {st:>5.0f}분  도달 {r['ok']:>6,}칸")
        if prev is not None and r["ok"] > prev:
            mono = False
        prev = r["ok"]
    print(f"    단조 감소 → {'PASS' if mono else 'FAIL'}")
    if not mono:
        fails.append("작업 시간을 늘렸는데 도달 칸이 늘었다")

    print()
    print("[6] 경사 차단이 실제로 작동하는가")
    blocked_cells = [c for c in cells if c["slope_deg"] > SLOPE_BLOCK]
    r = run(prof, load, speed, station_min, lat)
    reached_blocked = sum(1 for i, _, _ in r["ok_list"] if cells[i]["slope_deg"] > SLOPE_BLOCK)
    print(f"    경사 {SLOPE_BLOCK:.0f}° 초과 칸 {len(blocked_cells):,}개 · "
          f"그중 도달 가능으로 센 칸 {reached_blocked}개 → "
          f"{'PASS' if reached_blocked == 0 else 'FAIL'}")
    if reached_blocked:
        fails.append("통행 차단 칸을 도달 가능으로 셌다")

    print()
    print("[7] 반대 방향 시험 — 암석 피복 규칙을 끄면 도달 칸이 늘어야 한다")
    global ROCK_COEF
    keep = ROCK_COEF
    ROCK_COEF = 0.0
    r0 = run(prof, load, speed, station_min, lat)
    ROCK_COEF = keep
    r1 = run(prof, load, speed, station_min, lat)
    print(f"    rock 계수 0 → {r0['ok']:,}칸 · 계수 {keep:.0f} → {r1['ok']:,}칸 → "
          f"{'PASS' if r0['ok'] >= r1['ok'] else 'FAIL'}")
    if r0["ok"] < r1["ok"]:
        fails.append("암석 비용을 껐는데 도달 칸이 줄었다 — 규칙이 반대로 걸렸다")
    if r0["ok"] == r1["ok"]:
        print("    (주의) 값이 같다 — 이 조건에서는 암석 규칙이 판정을 바꾸지 않는다")

    print()
    print("[8] 반대 방향 시험 — 프로필을 바꾸면 결과가 달라져야 한다")
    outs = []
    for labl, kw in PROFILES:
        r = run(build_profile(**kw), load, speed, station_min, lat)
        outs.append(r["ok"])
        print(f"    {labl:<28} 도달 {r['ok']:>6,}칸")
    print(f"    서로 다른 값 {len(set(outs))}가지 → {'PASS' if len(set(outs)) > 1 else 'FAIL'}")
    if len(set(outs)) == 1:
        fails.append("프로필을 바꿨는데 경로 적분 결과가 모두 같다")

    print()
    if fails:
        for f_ in fails:
            print(f"FAIL  {f_}")
        return 1
    print("모두 PASS — 경로 적분이 경사·암석을 물고 있고, 평지 가정보다 보수적이며 방향도 맞다.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="경로의 경사를 따라 적분한 복귀 판정")
    ap.add_argument("--mass", type=float, default=DEF_MASS)
    ap.add_argument("--vo2peak", type=float, default=DEF_VO2PEAK)
    ap.add_argument("--age", type=int, default=DEF_AGE)
    ap.add_argument("--eta", type=float, default=DEF_ETA)
    ap.add_argument("--height", type=float, default=None, help="BMI 점검·기록용")
    ap.add_argument("--load", type=float, default=DEF_LOAD)
    ap.add_argument("--speed", type=float, default=DEF_SPEED)
    ap.add_argument("--station-min", type=float, default=DEF_STATION)
    ap.add_argument("--compare", action="store_true", help="평지 가정과 비교")
    ap.add_argument("--profiles", action="store_true", help="프로필별 경로 적분")
    ap.add_argument("--verify", action="store_true", help="검증·반대 방향 시험")
    a = ap.parse_args()

    if a.verify:
        return verify(a.load, a.speed, a.station_min)
    if a.compare:
        compare_flat(a.load, a.speed, a.station_min)
        return 0
    if a.profiles:
        profiles_table(a.load, a.speed, a.station_min)
        return 0
    prof = build_profile(a.mass, a.vo2peak, a.age, a.eta, a.height)
    for w in profile_warnings(prof):
        print(f"  [경고] {w}")
    show(prof, run(prof, a.load, a.speed, a.station_min), a.load, a.speed, a.station_min)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
