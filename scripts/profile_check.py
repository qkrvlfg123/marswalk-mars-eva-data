# -*- coding: utf-8 -*-
"""개인 프로필 파라미터화 점검 — 데이터 없이 수 초에 끝납니다.

두 가지를 봅니다.

1) 되돌림 보장: 인자를 주지 않은 기본 프로필(체중 80kg·34세·VO2peak 37.5)이
   커밋된 data/synthetic_eva.json 을 그대로 재현하는가. 파라미터화 때문에 기존
   결과가 바뀌면 안 됩니다. 보정식 계수는 그 JSON 의 _model 문자열에서 읽으므로
   PhysioNet 원본 데이터가 없어도 돌아갑니다.

2) 반대 방향 시험: 프로필을 바꾸면 체인을 따라 값이 실제로 달라지는가.
   체중을 바꿨는데 대사율이 그대로면 파라미터가 연결되지 않은 것이므로 FAIL 로 끝냅니다.

실행:  python scripts/profile_check.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 표준 라이브러리만 씁니다. CI 는 의존성을 설치하지 않고 이 검증을 돌립니다. 그래서
# `calibrate_hr` 가 아니라 `biomodel` 에서 받습니다. 같은 정의이고, `calibrate_hr` 는
# PhysioNet 회귀에 numpy 가 필요해 임포트만으로도 CI 에서 죽습니다.
from biomodel import AEROBIC_CAP, build_profile, grade_pct, pandolf  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(REPO, "data", "synthetic_eva.json")
SLOPE_DEG, LOAD_KG, SPEED = 15, 25, 1.0      # 반대 방향 시험에 쓰는 한 지점


def step(prof, slope_deg, load_kg, intercept, slope):
    g = grade_pct(slope_deg)
    mw = pandolf(prof, load_kg, SPEED, g)
    o2 = mw / 348
    pct = o2 / prof["vo2abs_L_min"]
    hr = min(intercept + slope * pct, prof["hrmax_bpm"])
    return mw, o2, pct, hr


def main():
    fails = []
    doc = json.load(open(JSON_PATH, encoding="utf-8"))
    m = re.search(r"HR = ([\d.]+) \+ ([\d.]+)\*pctVO2 \(R2=([\d.]+)\), HRmax cap (\d+)",
                  doc["_model"])
    if not m:
        print("FAIL  _model 문자열에서 보정식을 읽지 못했습니다")
        return 1
    icept, slp, r2, hrcap = float(m[1]), float(m[2]), float(m[3]), int(m[4])
    print(f"커밋된 보정식  HR = {icept} + {slp}*%VO2  (R2={r2}), HRmax {hrcap}")

    base = build_profile()
    print(f"기본 프로필    체중 {base['mass_kg']}kg · {base['age_yr']}세 · "
          f"VO2peak {base['vo2peak_ml_kg_min']} → VO2abs {base['vo2abs_L_min']:.2f} L/min · "
          f"HRmax {base['hrmax_bpm']} bpm")
    if base["hrmax_bpm"] != hrcap:
        fails.append(f"기본 HRmax {base['hrmax_bpm']} != JSON {hrcap}")

    print()
    print("[1] 되돌림 보장 — 기본 프로필이 커밋된 JSON 을 재현하는가")
    bad = 0
    for s in doc["scenario"]:
        _, o2, pct, hr = step(base, s["slope_deg"], s["load_kg"], icept, slp)
        same = (round(pct, 2) == s["pctVO2"] and round(hr) == s["HR_bpm"]
                and round(o2, 2) == s["O2_Lmin"]
                and bool(pct <= AEROBIC_CAP) == s["sustainable"])
        if not same:
            bad += 1
            print(f"    불일치 t={s['t_min']}분  %VO2 {round(pct, 2)}/{s['pctVO2']}  "
                  f"HR {round(hr)}/{s['HR_bpm']}  O2 {round(o2, 2)}/{s['O2_Lmin']}")
    print(f"    {len(doc['scenario'])}스텝 중 불일치 {bad}건 → " + ("PASS" if bad == 0 else "FAIL"))
    if bad:
        fails.append(f"기본값 재현 실패 {bad}건")

    print()
    print(f"[2] 반대 방향 시험 — 프로필을 바꾸면 값이 달라지는가 (경사 {SLOPE_DEG}°, 하중 {LOAD_KG}kg)")
    print(f"    {'프로필':<30}{'대사율':>8}{'산소':>9}{'%VO2':>8}{'심박':>8}")
    rows = []
    for lab, kw in [("기본 80kg · 34세 · VO2peak 37.5", {}),
                    ("55kg · 28세 · VO2peak 42", dict(mass=55, age=28, vo2peak=42)),
                    ("95kg · 45세 · VO2peak 30", dict(mass=95, age=45, vo2peak=30)),
                    ("기본 + 지형계수 2.5 (거친 레골리스)", dict(eta=2.5))]:
        prof = build_profile(**kw)
        mw, o2, pct, hr = step(prof, SLOPE_DEG, LOAD_KG, icept, slp)
        rows.append((lab, mw, pct))
        print(f"    {lab:<30}{mw:>7.0f}W{o2:>8.2f}L{pct:>8.2f}{round(hr):>7}bpm"
              + ("" if pct <= AEROBIC_CAP else "   (지속 불가)"))
    mws = [r[1] for r in rows]
    if len(set(round(x, 3) for x in mws)) < len(mws):
        fails.append("프로필을 바꿨는데 대사율이 같습니다. 파라미터가 체인에 연결되지 않았습니다")
    if not fails and max(mws) - min(mws) < 1.0:
        fails.append("대사율 변화폭이 1W 미만 — 파라미터가 사실상 반영되지 않았습니다")

    print()
    print("키는 Pandolf 식에 항이 없어 대사율에 들어가지 않습니다. BMI 점검·기록용으로만 받습니다.")
    prof = build_profile(mass=70, height=175)
    print(f"    예: 체중 70kg · 키 175cm → BMI {prof['bmi']}  "
          f"(대사율 {pandolf(prof, LOAD_KG, SPEED, grade_pct(SLOPE_DEG)):.0f}W, "
          f"키를 바꿔도 같습니다)")

    print()
    if fails:
        for f in fails:
            print(f"FAIL  {f}")
        return 1
    print("모두 PASS — 기본값은 그대로이고, 프로필은 체인을 따라 반영됩니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
