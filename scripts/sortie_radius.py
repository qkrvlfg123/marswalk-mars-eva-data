#!/usr/bin/env python3
"""목적지 작업 시간을 넣은 복귀 반경 — 실제 축척에서 게이트가 작동하는 조건.

배경
----
`walkback_check.py --real-scale` 로 재어 보면 소모품 기준 복귀 반경이 8 km 를
넘습니다. 격자는 기지에서 최대 4,666 m 이므로 **실제 축척에서는 복귀선이 격자
밖에 있어 게이트가 한 칸도 잠그지 않습니다.** 데모가 거리를 1/30 로 압축해 쓰는
이유이기도 합니다.

빠진 것은 목적지에서 쓰는 시간입니다. EVA 는 걸어갔다 걸어오는 활동이 아니라
목적지에서 시료를 채취하고 관측하는 활동이고, 그 시간에도 소모품이 줄어듭니다.
아폴로 J 미션의 EVA 도 정류점(station)마다 작업 시간을 잡아 두었습니다.

계산
----
작업 시간 S(분)를 확보한 상태의 왕복 가능 반경. 소모품 k 마다

  (왕복 시간/60) · 소모율_k(보행 대사율) + (S/60) · 소모율_k(작업 대사율) <= 1 - RESERVE
  r_k = 분당보행거리 · 30 · [ (1 - RESERVE) - (S/60)·소모율_k(작업) ] / 소모율_k(보행)

여기서 소모율_k(대사율) = 1 / 지속시간_k(대사율) 이고 지속시간은
`consumable_rates.py` 의 소모품별 물리 소모율에서 나옵니다. 반경은 네 소모품의
최솟값이고, 제약 소모품도 함께 돌려줍니다.

작업 대사율은 공칭값 930 BTU/hr 을 씁니다(`data/consumables.json`
`nominal_metabolic_BTU_hr`). 시료 채취는 보행보다 가볍다는 가정입니다.

실행
----
  python scripts/sortie_radius.py            # 작업 시간 × 하중 표, 잠기는 칸 수
  python scripts/sortie_radius.py --verify   # 게이트 작동 조건 확인
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from consumable_rates import hours_by_consumable, NOMINAL_BTU      # noqa: E402
from gridgeo import base_distances  # noqa: E402
from biomodel import (DEF_AGE, DEF_ETA, DEF_MASS, DEF_VO2PEAK,  # noqa: E402
                      build_profile, pandolf, profile_warnings, step_metrics)

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

RESERVE = 0.15
W_TO_BTU = 3.412
NAMES = {"o2": "산소", "fw": "냉각수", "co": "CO2", "ba": "배터리",
         "ae": "유산소능력"}


def radius_m(prof, load: float, speed: float, station_min: float) -> tuple:
    """작업 시간을 확보한 왕복 반경(m)과 제약 소모품.

    소모품 네 개(산소·냉각수·CO2·배터리) 외에 **사람의 유산소 능력**도 제약으로 봅니다.
    보행 조건에서 %VO2 가 1.0 을 넘으면 그 속도·하중으로는 애초에 걸을 수 없으므로
    반경을 0 으로 둡니다(제약 `ae`). 소모품만 보면 체력이 모자란 사람에게도 먼 칸을
    열어 주게 됩니다.
    """
    pace = speed * 60.0                                   # 실제 축척 m/min
    btu_walk = pandolf(prof, load, speed) * W_TO_BTU
    h_walk = hours_by_consumable(btu_walk)
    h_station = hours_by_consumable(NOMINAL_BTU)
    out = {}
    for k in h_walk:
        left = (1.0 - RESERVE) - (station_min / 60.0) / h_station[k]
        out[k] = max(0.0, pace * 30.0 * left * h_walk[k])
    m = step_metrics(prof, load, speed)
    if not m["sustainable"]:
        out["ae"] = 0.0
    bind = min(out, key=out.get)
    return out[bind], bind, out


def grid_distances() -> list:
    """기지로부터의 거리(m), 오름차순.

    예전에는 `rover_m` 을 썼는데 그것은 **최근접 퍼서비어런스 웨이포인트까지의
    거리**(S5 점수용)이고 기지 거리가 아닙니다. 기지 칸의 `rover_m` 조차 71 m입니다.
    복귀 게이트는 기지 거리와 비교해야 하므로 격자 좌표에서 직접 구합니다(docs/15_path_integral.md).
    """
    return base_distances()


def locked(dists: list, r: float) -> tuple:
    n = sum(1 for d in dists if d > r)
    return n, (n / len(dists) * 100.0 if dists else 0.0)


def main() -> int:
    ap = argparse.ArgumentParser(description="작업 시간을 넣은 복귀 반경")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--mass", type=float, default=None,
                    help="체중 kg. 주지 않으면 data/crew_spec.json 의 대표값")
    ap.add_argument("--vo2peak", type=float, default=None,
                    help="VO2peak ml/kg/min. 주지 않으면 crew_spec.json 값")
    ap.add_argument("--age", type=int, default=None, help="나이. 주지 않으면 crew_spec.json 값")
    ap.add_argument("--eta", type=float, default=DEF_ETA, help=f"지형 계수 (기본 {DEF_ETA})")
    ap.add_argument("--height", type=float, default=None, help="키 cm. BMI 점검·기록용")
    args = ap.parse_args()

    crew = json.loads((REPO / "data" / "crew_spec.json").read_text(encoding="utf-8"))
    equip = json.loads((REPO / "data" / "equipment.json").read_text(encoding="utf-8"))

    def crew_val(key, fallback):
        try:
            return float(crew[key]["value"])
        except (KeyError, TypeError, ValueError):
            return fallback

    prof = build_profile(
        mass=args.mass if args.mass is not None else crew_val("weight_kg", DEF_MASS),
        vo2peak=args.vo2peak if args.vo2peak is not None else crew_val("vo2peak_ml_kg_min", DEF_VO2PEAK),
        age=int(args.age if args.age is not None else crew_val("age_yr", DEF_AGE)),
        eta=args.eta, height=args.height)
    for w in profile_warnings(prof):
        print(f"  [경고] {w}")
    mass = prof["mass_kg"]
    base_l = float(equip["_default_L_kg"])
    suit = equip.get("suit_kg", {})
    loads = [("공구·시료 20 kg", base_l)]
    if suit:
        loads.append((f"+ 수트 {suit['low_kg']} kg", base_l + float(suit["low_kg"])))
    dists = grid_distances()

    if args.verify:
        print(f"격자 {len(dists)}칸 · 기지 거리 최대 {dists[-1]:.0f} m")
        checks = []
        r0, b0, _ = radius_m(prof, base_l, args.speed, 0.0)
        n0, _ = locked(dists, r0)
        checks.append(("작업 시간 0분에서는 게이트가 작동하지 않음", n0 == 0,
                       f"반경 {r0:.0f} m · 잠김 {n0}칸"))
        r3, b3, _ = radius_m(prof, base_l, args.speed, 180.0)
        n3, p3 = locked(dists, r3)
        checks.append(("작업 180분이면 격자 안에서 게이트가 작동", n3 > 0,
                       f"반경 {r3:.0f} m · 잠김 {n3}칸({p3:.1f}%) · 제약 {NAMES[b3]}"))
        rs, bs, _ = radius_m(prof, base_l + float(suit["low_kg"]), args.speed, 180.0)
        checks.append(("같은 작업 시간에서 수트 하중이 반경을 더 줄임", rs < r3,
                       f"수트 포함 {rs:.0f} m < 공구만 {r3:.0f} m"))
        ok = True
        for label, passed, detail in checks:
            print(f"  [{'통과' if passed else '실패'}] {label} — {detail}")
            ok = ok and passed
        print("판정:", "작업 시간을 넣으면 실제 축척에서 게이트가 의미를 가진다" if ok else "확인 실패")
        return 0 if ok else 1

    print(f"\n체중 {mass:.0f} kg · 속도 {args.speed} m/s · 실제 축척 · 예비분 {RESERVE*100:.0f}%")
    print(f"작업 대사율 {NOMINAL_BTU:.0f} BTU/hr · 격자 {len(dists)}칸(기지 거리 최대 {dists[-1]:.0f} m)\n")
    for name, load in loads:
        btu = pandolf(prof, load, args.speed) * W_TO_BTU
        print(f"{name} — 보행 대사율 {btu:.0f} BTU/hr")
        print(f"  {'작업시간':>8} {'반경(m)':>9} {'제약':>7} {'잠기는 칸':>10} {'비율':>7}")
        for s in (0, 60, 120, 180, 240, 300):
            r, b, _ = radius_m(prof, load, args.speed, float(s))
            n, p = locked(dists, r)
            mark = "" if n == 0 else "  ← 게이트 작동"
            print(f"  {s:>6}분 {r:>9.0f} {NAMES[b]:>7} {n:>9}칸 {p:>6.1f}%{mark}")
        print()
    print("작업 시간이 0 이면 반경이 격자를 모두 덮어 게이트가 한 칸도 잠그지 않습니다.")
    print("목적지 작업 시간을 확보하면 반경이 줄고, 먼 칸이 실제로 잠깁니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
