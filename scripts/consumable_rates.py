#!/usr/bin/env python3
"""소모품별 소모율 분리 — 공용 지속시간 곡선 대 물리 소모율.

배경
----
`data/consumables.json` 의 `duration_vs_workload` 는 소모품 4종 중 대사율에
비례하는 3종(산소·냉각수·CO2)에 **같은 곡선 하나**를 적용했습니다. 그래서 세
소모품의 남은 시간이 서로 구분되지 않고, 어느 것이 먼저 바닥나는지도 잔량
비율 차이로만 결정됐습니다.

같은 파일의 아폴로 12 텔레메트리는 네 소모품의 잔여시간이 서로 달랐고
(O2 2.2h · 냉각수 2.4h · CO2 2.1h · 전력 0.72h) **전력이 가장 먼저** 바닥났습니다.
공용 곡선으로는 이 순서를 만들 수 없습니다.

이 스크립트는 소모품마다 물리 소모율을 따로 계산해, 작업률별로 어느 것이
한계를 정하는지 보여 줍니다.

소모율 근거
----
산소   대사 에너지 → 산소 소비량. 산소 1 L 당 약 20.9 kJ(열량 당량), 산소 밀도
       1.429 g/L. 사용 가능 산소량은 공표 공칭값(930 BTU/hr 에서 8시간)에 맞춘
       역산값이며 측정값이 아닙니다.
냉각수 승화식 냉각기는 열을 물의 승화로 버립니다. 버릴 열 = 대사열 + 전장 발열,
       물의 승화 잠열 약 1,220 BTU/lb.
CO2    CO2 생성량 = 산소 소비량 × (44/32) × 호흡지수(0.9). LiOH 는 이론적으로
       1 lb 당 CO2 0.919 lb 를 흡수하고, 실제 이용률은 그보다 낮습니다(0.85 가정).
배터리 대사율과 무관한 일정 전력. 390 Wh / 8시간 = 48.75 W.

실행
----
  python scripts/consumable_rates.py            # 작업률별 비교표
  python scripts/consumable_rates.py --verify    # 아폴로 12 순서 재현 확인
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = Path(__file__).resolve().parents[1]

# --- 물리 상수와 근거 -------------------------------------------------------
KJ_PER_L_O2 = 20.9          # 산소 1 L 의 열량 당량(간접열량측정 표준값)
O2_G_PER_L = 1.429          # 산소 밀도(0 도, 1 atm)
BTU_TO_KJ = 1.05506
LB_PER_G = 1.0 / 453.592
SUBLIMATION_BTU_LB = 1220.0  # 물의 승화 잠열(약 2,840 kJ/kg)
LIOH_CO2_PER_LB = 0.919      # LiOH 1 lb 의 이론 CO2 흡수량
LIOH_UTILIZATION = 0.85      # 실제 이용률 가정(이론 용량 전부를 쓰지 못합니다)
RQ = 0.9                     # 호흡지수. 작업 중 값
CO2_PER_O2_MASS = (44.0 / 32.0) * RQ
BATTERY_WH = 390.0
BATTERY_W = 48.75            # 390 Wh / 8 h
W_TO_BTU = 3.412

NOMINAL_BTU = 930.0         # 공칭 대사율
NOMINAL_HOURS = 8.0         # 그때의 공표 지속시간
FEEDWATER_LB = 11.5         # 아폴로 15-17 PLSS 냉각수
LIOH_LB = 3.12              # LiOH 카트리지

# 공용 곡선(기존 방식). BTU/hr -> 시간
DUR_CURVE = [(930.0, 8.0), (1200.0, 6.0), (1600.0, 5.0)]


def o2_rate_lb_hr(btu_hr: float) -> float:
    """대사율 → 산소 소비량(lb/hr)."""
    kj_hr = btu_hr * BTU_TO_KJ
    liters = kj_hr / KJ_PER_L_O2
    return liters * O2_G_PER_L * LB_PER_G


O2_USABLE_LB = o2_rate_lb_hr(NOMINAL_BTU) * NOMINAL_HOURS   # 공칭값 역산


def water_rate_lb_hr(btu_hr: float) -> float:
    """버릴 열(대사열 + 전장 발열) → 승화 냉각수 소모량(lb/hr)."""
    heat = btu_hr + BATTERY_W * W_TO_BTU
    return heat / SUBLIMATION_BTU_LB


def co2_rate_lb_hr(btu_hr: float) -> float:
    """대사율 → CO2 생성량(lb/hr)."""
    return o2_rate_lb_hr(btu_hr) * CO2_PER_O2_MASS


def shared_curve_hours(btu_hr: float) -> float:
    """기존 공용 지속시간 곡선 보간."""
    if btu_hr <= DUR_CURVE[0][0]:
        return DUR_CURVE[0][1]
    if btu_hr >= DUR_CURVE[-1][0]:
        return DUR_CURVE[-1][1]
    for (b0, h0), (b1, h1) in zip(DUR_CURVE, DUR_CURVE[1:]):
        if btu_hr <= b1:
            return h0 + (h1 - h0) * (btu_hr - b0) / (b1 - b0)
    return DUR_CURVE[-1][1]


def hours_by_consumable(btu_hr: float) -> dict:
    """소모품별 만충 기준 지속시간(시간)."""
    lioh_co2 = LIOH_LB * LIOH_CO2_PER_LB * LIOH_UTILIZATION
    return {
        "o2": O2_USABLE_LB / o2_rate_lb_hr(btu_hr),
        "fw": FEEDWATER_LB / water_rate_lb_hr(btu_hr),
        "co": lioh_co2 / co2_rate_lb_hr(btu_hr),
        "ba": BATTERY_WH / BATTERY_W,
    }


NAMES = {"o2": "산소", "fw": "냉각수", "co": "CO2", "ba": "배터리"}


def table(workloads) -> None:
    print(f"사용 가능 산소 {O2_USABLE_LB:.2f} lb(공칭 역산) · 냉각수 {FEEDWATER_LB} lb · "
          f"LiOH {LIOH_LB} lb(흡수 {LIOH_LB * LIOH_CO2_PER_LB * LIOH_UTILIZATION:.2f} lb) · 배터리 {BATTERY_WH} Wh")
    print()
    print("대사율       소모율(lb/hr)                 지속시간(시간)                      제약     공용곡선")
    print("BTU/hr    산소    냉각수   CO2      산소   냉각수   CO2   배터리")
    for btu in workloads:
        h = hours_by_consumable(btu)
        binding = min(h, key=h.get)
        print(f"{btu:6.0f}  {o2_rate_lb_hr(btu):6.3f}  {water_rate_lb_hr(btu):6.3f}  "
              f"{co2_rate_lb_hr(btu):6.3f}   {h['o2']:6.2f}  {h['fw']:6.2f}  {h['co']:5.2f}  "
              f"{h['ba']:6.2f}   {NAMES[binding]:>6}  {shared_curve_hours(btu):6.2f}")


def verify() -> int:
    """개선 확인 — (1) 저강도에서 전력이 한계가 되는가, (2) 고강도에서 산소로
    바뀌는가, (3) 냉각수와 CO2 가 서로 구분되는가. 공용 곡선은 (1)~(3) 모두
    만들 수 없습니다."""
    data = json.loads((REPO / "data" / "consumables.json").read_text(encoding="utf-8"))
    print("텔레메트리 기록:", data.get("telemetry_note", ""))
    checks = []

    low = hours_by_consumable(700.0)
    b_low = min(low, key=low.get)
    checks.append(("저강도(700 BTU/hr) 제약이 배터리", b_low == "ba",
                   " < ".join(f"{NAMES[k]} {low[k]:.1f}h" for k in sorted(low, key=low.get))))

    high = hours_by_consumable(1600.0)
    b_high = min(high, key=high.get)
    checks.append(("고강도(1600 BTU/hr) 제약이 산소", b_high == "o2",
                   " < ".join(f"{NAMES[k]} {high[k]:.1f}h" for k in sorted(high, key=high.get))))

    nom = hours_by_consumable(NOMINAL_BTU)
    gap = abs(nom["fw"] - nom["co"]) / nom["fw"]
    checks.append(("냉각수와 CO2 가 구분됨(차이 1% 이상)", gap > 0.01,
                   f"냉각수 {nom['fw']:.2f}h vs CO2 {nom['co']:.2f}h (차이 {gap*100:.1f}%)"))

    mid = hours_by_consumable(1100.0)
    err = abs(min(mid.values()) - shared_curve_hours(1100.0)) / shared_curve_hours(1100.0)
    checks.append(("공표 곡선과 중간 구간 일치(오차 10% 이내)", err < 0.10,
                   f"모델 {min(mid.values()):.2f}h vs 공표 {shared_curve_hours(1100.0):.2f}h (오차 {err*100:.1f}%)"))

    ok = True
    for label, passed, detail in checks:
        print(f"  [{'통과' if passed else '실패'}] {label} — {detail}")
        ok = ok and passed
    print()
    print("주의 — 텔레메트리의 세 소모품 상대 순서(CO2 < O2 < 냉각수)까지 재현하지는 못합니다.")
    print("      소모품별 분당 소모량 실측값이 없어 용량과 물리 상수로만 계산한 결과입니다.")
    print("판정:", "소모품 구분 성립" if ok else "확인 실패")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="소모품별 물리 소모율 비교")
    ap.add_argument("--verify", action="store_true", help="아폴로 12 순서 재현 확인")
    args = ap.parse_args()
    if args.verify:
        return verify()
    table([700, 930, 1100, 1200, 1400, 1600, 1800])
    print()
    print("공용 곡선은 산소·냉각수·CO2 에 같은 값을 주므로 세 소모품을 구분하지 못합니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
