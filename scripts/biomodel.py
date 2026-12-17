# -*- coding: utf-8 -*-
"""생체 모델 공용 모듈 — 대사율·산소·운동강도·심박을 한 곳에서 계산합니다.

Pandolf 식이 `calibrate_hr.py` 와 `sortie_radius.py` 에 따로 적혀 있어, 한쪽만
고치면 두 결과가 조용히 달라질 수 있었습니다. 여기로 모읍니다. 표준 라이브러리만 씁니다
(numpy·pandas 가 없는 환경에서도 불러올 수 있어야 합니다).

체인
----
    경사(DEM) + 하중  →  대사율 M_W (Pandolf, 화성 중력)
    M_W               →  산소 소모율 O2 = M_W / 348      [산소 1 L ≈ 20.9 kJ]
    O2                →  운동강도 %VO2 = O2 / VO2abs     [VO2abs = VO2peak·체중/1000]
    %VO2              →  심박 HR = a + b·%VO2            [PhysioNet 실측 보정, 상한 220−나이]

사람별로 바뀌는 값은 네 개입니다. 체중, VO2peak, 나이, 지형 계수.
키는 Pandolf 식에 항이 없어 대사율에 들어가지 않습니다(BMI 점검·기록용).
"""
import math

GMARS = 0.38          # 화성 중력비
O2_KJ_PER_L = 348     # 대사율 W → 산소 L/min 환산 (산소 1 L ≈ 20.9 kJ)
AEROBIC_CAP = 1.0     # %VO2 상한. 넘으면 그 조건으로는 지속할 수 없습니다.
                      # 체력(W') 모델의 지속가능 임계 0.35 와는 다른 기준입니다.

DEF_MASS, DEF_VO2PEAK, DEF_AGE, DEF_ETA = 80.0, 37.5, 34, 2.0


def build_profile(mass=DEF_MASS, vo2peak=DEF_VO2PEAK, age=DEF_AGE,
                  eta=DEF_ETA, height=None):
    """사람별 상수를 한 묶음으로 만듭니다.

    모델 체인에 실제로 들어가는 값은 네 개입니다.
      mass    : Pandolf 의 체중 항 M. 대사율에 직접 들어갑니다.
      vo2peak : VO2abs = vo2peak·mass/1000 (L/min). %VO2 의 분모입니다.
      age     : HRmax = 220 − age. 심박 보정식의 외삽을 여기서 끊습니다.
      eta     : 지형 계수. 레골리스를 모래로 근사해 2.0 을 기본값으로 둡니다.

    키(height)는 Pandolf 식에 항이 없어 대사율에 들어가지 않습니다. 받아 두는 것은
    BMI 로 입력 조합이 타당한지 점검하고 출력에 기록하기 위해서입니다. 키를 모델에
    넣으려면 열부하(체표면적)나 보폭 기반 속도 추정 같은 모델을 새로 붙여야 하고,
    근거 문헌 없이 식을 만들지 않기로 했습니다.
    """
    prof = {"mass_kg": float(mass), "vo2peak_ml_kg_min": float(vo2peak),
            "age_yr": int(age), "eta_terrain": float(eta),
            "vo2abs_L_min": float(vo2peak) * float(mass) / 1000.0,
            "hrmax_bpm": 220 - int(age)}
    if height:
        h = float(height) / 100.0
        prof["height_cm"] = float(height)
        prof["bmi"] = round(float(mass) / (h * h), 1)
        prof["_height_note"] = "BMI 점검·기록용. Pandolf 대사율 식에는 들어가지 않습니다"
    return prof


def profile_warnings(prof):
    """입력 조합이 타당한지 봅니다. 값을 고치지 않고 경고 문자열만 돌려줍니다."""
    w = []
    if "bmi" in prof and not 15.0 <= prof["bmi"] <= 40.0:
        w.append(f"BMI {prof['bmi']} — 체중·키 조합을 확인할 것")
    if not 35.0 <= prof["mass_kg"] <= 150.0:
        w.append(f"체중 {prof['mass_kg']} kg — 범위를 확인할 것")
    if not 15.0 <= prof["vo2peak_ml_kg_min"] <= 80.0:
        w.append(f"VO2peak {prof['vo2peak_ml_kg_min']} — 범위를 확인할 것")
    if not 18 <= prof["age_yr"] <= 70:
        w.append(f"나이 {prof['age_yr']} — 범위를 확인할 것")
    return w


def grade_pct(slope_deg):
    """경사(도) → Pandolf 가 받는 경사(%)."""
    return math.tan(math.radians(slope_deg)) * 100.0


def pandolf(prof, load_kg, speed_ms, grade_pct_val=0.0):
    """Pandolf 대사율 (W). 화성 중력을 경사 항에 반영합니다."""
    m, eta = prof["mass_kg"], prof["eta_terrain"]
    return (1.5 * m + 2.0 * (m + load_kg) * (load_kg / m) ** 2
            + eta * (m + load_kg) * (1.5 * speed_ms ** 2
                                     + 0.35 * speed_ms * grade_pct_val * GMARS))


STAND_COEF = 1.5   # Pandolf 식의 첫 항 1.5·M = 서 있을 때의 대사율


def metabolic_W(prof, load_kg, speed_ms, grade_pct_val=0.0):
    """바닥을 둔 대사율(W).

    Pandolf 식은 급한 내리막에서 음수를 냅니다(하중 20kg·1 m/s·경사 -20% 에서 -99 W).
    걸어 내려가며 에너지를 만들 수는 없으므로, **서 있을 때의 대사율**(식의 첫 항
    1.5·M)을 바닥으로 둡니다. 원식이 유효한 범위는 대략 경사 -10~+20% 이고, 이 격자에서
    구간 경사의 99%가 ±12.4% 안에 들어 바닥에 닿는 구간은 1% 안팎입니다.

    `pandolf()` 는 원식 그대로 남겨 둡니다. 기존 검증과 문서 수치가 그 값을 씁니다.
    """
    return max(pandolf(prof, load_kg, speed_ms, grade_pct_val),
               STAND_COEF * prof["mass_kg"])


def step_metrics(prof, load_kg, speed_ms, slope_deg=0.0, hr_intercept=None, hr_slope=None):
    """한 지점의 대사율·산소·%VO2·심박과 지속 가능 여부."""
    mw = pandolf(prof, load_kg, speed_ms, grade_pct(slope_deg))
    o2 = mw / O2_KJ_PER_L
    pct = o2 / prof["vo2abs_L_min"]
    out = {"metabolic_W": mw, "o2_L_min": o2, "pctVO2": pct,
           "sustainable": bool(pct <= AEROBIC_CAP)}
    if hr_intercept is not None and hr_slope is not None:
        out["hr_bpm"] = min(hr_intercept + hr_slope * pct, prof["hrmax_bpm"])
    return out
