#!/usr/bin/env python3
"""수트 질량을 Pandolf 하중 L 에 넣었을 때의 영향 계산.

배경
----
`data/equipment.json` 의 L 은 공구·시료통 등 '몸 밖 적재 하중'만 담고 있고
수트와 PLSS 질량은 M 에도 L 에도 들어 있지 않습니다(기성 Pandolf 관례).
수트 질량을 L 에 넣는 시나리오에서 대사율, 산소 소모, 보행 가능 거리,
복귀 반경이 어떻게 달라지는지 수치로 비교합니다.

모델 (docs/1_model_spec_handoff.md §1~§3)
----
  M_W      = 1.5·M + 2.0·(M+L)·(L/M)^2 + eta·(M+L)·(1.5·v^2 + 0.35·v·G·g_mars)
  O2_rate  = M_W / 348                      # L/min
  지속시간 = TANK / O2_rate                 # min, TANK = 500 L
  보행거리 = v · 지속시간                    # m
  복귀 반경 = (보행거리 - MAXWB·0.15) / 2    # m, 예비분 15%, 왕복이므로 2 로 나눔

데모는 보행거리 대신 상수 MAXWB=2000 m 를 씁니다. 이 스크립트는 상수를 쓰지 않고
대사율에서 보행거리를 유도해, 상수가 하중 변화에 반응하지 못하는 범위를 보여 줍니다.

실행
----
  python scripts/suit_mass_impact.py [--speed 1.0] [--grade 0] [--out docs/suit_mass_impact.md]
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
ETA = 2.0          # 지형계수, 화성 레골리스를 모래로 근사
G_MARS = 0.38
TANK_L = 500.0     # 산소 탱크 용량(L)
MAXWB_M = 2000.0   # 데모 상수: 만충 시 남은 총 보행거리(m)
RESERVE = 0.15     # 예비분 15%
KJ_PER_L_O2 = 348.0


def pandolf_watts(mass_kg: float, load_kg: float, speed_ms: float, grade_pct: float) -> float:
    """Pandolf 대사율(W). 경사항에만 화성 중력비를 적용합니다(모델스펙 §1)."""
    term_stand = 1.5 * mass_kg
    term_load = 2.0 * (mass_kg + load_kg) * (load_kg / mass_kg) ** 2
    term_walk = ETA * (mass_kg + load_kg) * (1.5 * speed_ms ** 2 + 0.35 * speed_ms * grade_pct * G_MARS)
    return term_stand + term_load + term_walk


def scenario_row(name: str, load_kg: float, mass_kg: float, speed_ms: float, grade_pct: float) -> dict:
    mw = pandolf_watts(mass_kg, load_kg, speed_ms, grade_pct)
    o2_rate = mw / KJ_PER_L_O2                      # L/min
    duration_min = TANK_L / o2_rate if o2_rate > 0 else float("inf")
    walk_m = speed_ms * 60.0 * duration_min
    radius_m = (walk_m - MAXWB_M * RESERVE) / 2.0
    return {
        "시나리오": name,
        "L(kg)": round(load_kg, 1),
        "대사율(W)": round(mw, 0),
        "산소소모(L/min)": round(o2_rate, 3),
        "탱크 지속(분)": round(duration_min, 0),
        "보행거리(m)": round(walk_m, 0),
        "복귀반경(m)": round(radius_m, 0),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="수트 질량의 하중 반영 영향 계산")
    ap.add_argument("--speed", type=float, default=1.0, help="보행 속도 m/s (기본 1.0)")
    ap.add_argument("--grade", type=float, default=0.0, help="경사 %% (복귀 구간은 0 으로 둡니다)")
    ap.add_argument("--out", type=Path, default=REPO / "docs" / "suit_mass_impact.md")
    args = ap.parse_args()

    crew = json.loads((REPO / "data" / "crew_spec.json").read_text(encoding="utf-8"))
    equip = json.loads((REPO / "data" / "equipment.json").read_text(encoding="utf-8"))
    mass = float(crew["weight_kg"]["value"])
    base_l = float(equip["_default_L_kg"])
    plss = float(equip["plss_kg"]["value"])
    suit = equip.get("suit_kg", {})

    scenarios = [("현재 기준: 공구·시료만", base_l)]
    if suit:
        lo = float(suit["low_kg"])
        hi = float(suit["high_kg"])
        scenarios += [
            (f"공구 + 수트 하한({lo:.0f}kg)", base_l + lo),
            (f"공구 + 수트 상한({hi:.0f}kg)", base_l + hi),
        ]
    scenarios.append((f"공구 + PLSS({plss:.0f}kg)", base_l + plss))

    rows = [scenario_row(n, l, mass, args.speed, args.grade) for n, l in scenarios]

    cols = list(rows[0].keys())
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    line = "  ".join(c.ljust(widths[c]) for c in cols)
    print(f"\n체중 {mass:.0f} kg · 속도 {args.speed} m/s · 경사 {args.grade}%")
    print(line)
    print("-" * len(line))
    for r in rows:
        print("  ".join(str(r[c]).ljust(widths[c]) for c in cols))

    base = rows[0]
    print(f"\n데모 상수 MAXWB = {MAXWB_M:.0f} m 기준 만충 복귀 반경: "
          f"{(MAXWB_M - MAXWB_M * RESERVE) / 2:.0f} m")
    print(f"현재 기준 대사율에서 유도한 보행거리: {base['보행거리(m)']:.0f} m")
    for r in rows[1:]:
        d_mw = (r["대사율(W)"] / base["대사율(W)"] - 1) * 100
        d_rad = (r["복귀반경(m)"] / base["복귀반경(m)"] - 1) * 100
        print(f"  {r['시나리오']}: 대사율 {d_mw:+.1f}%, 복귀반경 {d_rad:+.1f}%")

    # 문서 출력
    md = ["# 수트 질량 하중 반영 영향", "",
          f"`scripts/suit_mass_impact.py` 출력. 체중 {mass:.0f} kg, 속도 {args.speed} m/s, 경사 {args.grade}% 기준.", "",
          "| " + " | ".join(cols) + " |",
          "|" + "---|" * len(cols)]
    for r in rows:
        md.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    md += ["",
           f"- 데모 상수 `MAXWB = {MAXWB_M:.0f} m` 로 계산한 만충 복귀 반경은 "
           f"{(MAXWB_M - MAXWB_M * RESERVE) / 2:.0f} m 이고 하중과 무관하게 고정됩니다.",
           f"- 현재 기준(L = {base_l:.0f} kg) 대사율에서 유도한 보행거리는 {base['보행거리(m)']:.0f} m.",
           "- 하중이 늘면 대사율과 산소 소모가 늘어 보행거리와 복귀 반경이 함께 줄어듭니다. "
           "데모가 상수를 쓰는 동안에는 이 감소가 반영되지 않습니다."]
    args.out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n문서 저장: {args.out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
