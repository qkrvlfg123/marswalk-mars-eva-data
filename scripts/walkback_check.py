#!/usr/bin/env python3
"""복귀 반경 계산 방식 비교 — 상수 기반(기존) 대 대사율 유도(변경).

배경
----
기존 데모는 만충 보행거리를 상수 `MAXWB = 2000 m` 로 두고 복귀 반경을 계산했습니다.
이 방식은 하중이나 경사가 바뀌어도 반경이 변하지 않습니다.
변경안은 남은 산소량과 대사율에서 보행 가능 거리를 유도합니다.

  기존: rangeLeft = MAXWB · (o2 / TANK),  반경 = (rangeLeft − MAXWB·0.15) / 2
  변경: 귀환소요 = (현재거리 / 분당보행거리) · 산소소모율
        여유 = o2 − TANK·0.15 − 귀환소요
        반경 = 현재거리 + (여유 / 산소소모율) · 분당보행거리 / 2

이 스크립트는 데모의 시뮬레이션 루프를 그대로 재현해, 두 방식의
회차 지점(돌아서는 거리)과 복귀 완료 시 산소 잔량을 비교합니다.

데모 축척
----
1 틱 = 3분, 보행은 틱마다 `speed · 3 · 2` m 진행. 속도 1.0 m/s 에서 틱당 6 m 이고,
분당 보행거리는 `speed · 2` m/min 에 해당합니다. 공간 축척을 압축한 데모 설정이므로
변경안도 같은 축척을 사용합니다.

실행
----
  python scripts/walkback_check.py [--speed 1.0] [--grade 0]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from consumable_rates import hours_by_consumable      # noqa: E402  소모품별 물리 소모율

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass
ETA, G_MARS = 2.0, 0.38
TANK, RESERVE, O2SCALE, MAXWB = 500.0, 0.15, 0.80, 2000.0
O2W = 1.0 / 348.0
TICK_MIN = 3.0
W_TO_BTU = 3.412
BA_MIN = 480.0                                  # 배터리 지속시간(분). 대사율과 무관
DUR_CURVE = [(930.0, 480.0), (1200.0, 360.0), (1600.0, 300.0)]   # BTU/hr -> 분


def duration_min(btu: float) -> float:
    """소모품 지속시간 곡선 보간(consumables.json duration_vs_workload)."""
    if btu <= DUR_CURVE[0][0]:
        return DUR_CURVE[0][1]
    if btu >= DUR_CURVE[-1][0]:
        return DUR_CURVE[-1][1]
    for (b0, d0), (b1, d1) in zip(DUR_CURVE, DUR_CURVE[1:]):
        if btu <= b1:
            return d0 + (d1 - d0) * (btu - b0) / (b1 - b0)
    return DUR_CURVE[-1][1]


def pandolf(mass: float, load: float, speed: float, grade: float) -> float:
    return (1.5 * mass + 2.0 * (mass + load) * (load / mass) ** 2
            + ETA * (mass + load) * (1.5 * speed ** 2 + 0.35 * speed * grade * G_MARS))


def simulate(mass: float, load: float, speed: float, grade: float, mode: str,
             space_scale: float = 1.0 / 30.0, max_ticks: int = 200000) -> dict:
    """데모 루프 재현. 목표는 멀리 있다고 보고 반경에서 회차하도록 둡니다."""
    o2, walked, returning, turn_at = TANK, 0.0, False, None
    cons = {"fw": 1.0, "co": 1.0, "ba": 1.0}
    frac = {"o2": 1.0, "fw": 1.0, "co": 1.0, "ba": 1.0}      # rates 모드 전용
    bind_at_turn = None
    for _ in range(max_ticks):
        rate = pandolf(mass, load, speed, 0.0 if returning else grade) * O2W * O2SCALE
        if mode == "multi":
            pace = speed * 60.0 * space_scale
            mw_back = pandolf(mass, load, speed, 0.0)
            o2_rate = mw_back * O2W * O2SCALE
            dur_back = duration_min(mw_back * W_TO_BTU)
            back_min = walked / pace
            budget = {
                "o2": (o2 - TANK * RESERVE) / o2_rate if o2_rate > 0 else 0.0,
                "fw": (cons["fw"] - RESERVE) * dur_back,
                "co": (cons["co"] - RESERVE) * dur_back,
                "ba": (cons["ba"] - RESERVE) * BA_MIN,
            }
            bind = min(budget, key=budget.get)
            spare_min = budget[bind] - back_min
            radius = walked + (spare_min * pace / 2.0 if spare_min > 0 else 0.0)
            if not returning:
                bind_at_turn = bind
        elif mode == "rates":
            # 소모품마다 물리 소모율이 달라 지속시간이 각각 다릅니다(consumable_rates.py)
            pace = speed * 60.0 * space_scale
            mw_back = pandolf(mass, load, speed, 0.0)
            hrs_back = hours_by_consumable(mw_back * W_TO_BTU)
            budget = {k: (frac[k] - RESERVE) * hrs_back[k] * 60.0 for k in frac}
            bind = min(budget, key=budget.get)
            spare_min = budget[bind] - walked / pace
            radius = walked + (spare_min * pace / 2.0 if spare_min > 0 else 0.0)
            if not returning:
                bind_at_turn = bind
        elif mode == "const":
            range_left = MAXWB * (o2 / TANK)
            radius = max(0.0, (range_left - MAXWB * RESERVE) / 2.0)
        else:
            # 귀환 소요 산소와 예비분을 먼저 확보하고 남은 여유로 전진 가능 거리를 정합니다
            pace = speed * 60.0 * space_scale                      # 데모 축척: m/min
            need_back = (walked / pace) * rate      # 현 지점에서 기지까지 돌아갈 산소
            spare = o2 - TANK * RESERVE - need_back
            radius = walked + ((spare / rate) * pace / 2.0 if spare > 0 and rate > 0 else 0.0)

        walked += (-1.0 if returning else 1.0) * speed * 60.0 * TICK_MIN * space_scale
        if not returning and walked >= radius:
            returning, turn_at = True, walked
        if walked <= 0:
            walked = 0.0
            break
        o2 = max(0.0, o2 - rate * TICK_MIN)
        if mode == "rates":
            hrs_now = hours_by_consumable(
                pandolf(mass, load, speed, 0.0 if returning else grade) * W_TO_BTU)
            for k in frac:
                frac[k] = max(0.0, frac[k] - TICK_MIN / (hrs_now[k] * 60.0))
            if min(frac.values()) <= 0:
                break
        if mode == "multi":
            mw_now = pandolf(mass, load, speed, 0.0 if returning else grade)
            dur_now = duration_min(mw_now * W_TO_BTU)
            cons["fw"] = max(0.0, cons["fw"] - TICK_MIN / dur_now)
            cons["co"] = max(0.0, cons["co"] - TICK_MIN / dur_now)
            cons["ba"] = max(0.0, cons["ba"] - TICK_MIN / BA_MIN)
        if o2 <= 0:
            break
    return {
        "회차거리(m)": round(turn_at or 0.0, 0),
        "복귀시 산소(L)": round(o2, 0),
        "복귀시 산소(%)": round(frac["o2"] * 100 if mode == "rates" else o2 / TANK * 100, 1),
        "완주": walked <= 0 and o2 > 0,
        "제약 소모품": {"o2": "산소", "fw": "냉각수", "co": "CO2", "ba": "배터리"}.get(bind_at_turn, "-"),
        "남은 소모품(%)": ({k: round(v * 100, 1) for k, v in frac.items()} if mode == "rates"
                        else {k: round(v * 100, 1) for k, v in cons.items()} if mode == "multi"
                        else None),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="복귀 반경 계산 방식 비교")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--grade", type=float, default=0.0)
    ap.add_argument("--real-scale", action="store_true",
                    help="거리 압축 없이 실제 축척(1 m/s = 60 m/min)으로 계산")
    args = ap.parse_args()

    crew = json.loads((REPO / "data" / "crew_spec.json").read_text(encoding="utf-8"))
    equip = json.loads((REPO / "data" / "equipment.json").read_text(encoding="utf-8"))
    mass = float(crew["weight_kg"]["value"])
    base_l = float(equip["_default_L_kg"])
    suit = equip.get("suit_kg", {})

    loads = [("기본 공구·시료", base_l)]
    if suit:
        loads += [(f"공구 + 수트 하한({suit['low_kg']}kg)", base_l + float(suit["low_kg"])),
                  (f"공구 + 수트 상한({suit['high_kg']}kg)", base_l + float(suit["high_kg"]))]

    print(f"\n체중 {mass:.0f} kg · 속도 {args.speed} m/s · 경사 {args.grade}%")
    print(f"{'시나리오':28s} {'방식':10s} {'회차거리(m)':>12s} {'복귀시 산소(%)':>14s}  완주")
    print("-" * 78)
    for name, load in loads:
        for mode, label in (("const", "상수"), ("derived", "대사율유도"),
                            ("multi", "다중소모품"), ("rates", "소모율분리")):
            r = simulate(mass, load, args.speed, args.grade, mode,
                         space_scale=1.0 if args.real_scale else 1.0 / 30.0)
            extra = f"  제약={r['제약 소모품']}" if mode in ("multi", "rates") else ""
            print(f"{name:28s} {label:10s} {r['회차거리(m)']:>12.0f} "
                  f"{r['복귀시 산소(%)']:>14.1f}  {'예' if r['완주'] else '아니오'}{extra}")
    print("\n기본 하중에서 두 방식의 회차 거리가 비슷하면 변경이 기준 시나리오를 보존한다는 뜻입니다.")
    print("하중이 커질 때 상수 방식의 회차 거리가 그대로면 하중에 반응하지 않는다는 뜻입니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
