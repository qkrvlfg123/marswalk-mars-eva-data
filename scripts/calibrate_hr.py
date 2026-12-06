"""MARSWALK 심박: 실측 보정 + 합성 EVA 데이터 생성.
1) PhysioNet 트레드밀 실측(속도·심박·VO2)으로 심박과 %VO2 의 관계식을 보정
2) 보정식 + Pandolf(화성 보정)로 EVA 시나리오 합성 데이터 생성

출력은 `data/synthetic_eva.json` 형식을 그대로 따름:
  {"_source":…, "_model":…, "_sustainable_def":…, "scenario":[{t_min, slope_deg,
   load_kg, pctVO2, HR_bpm, O2_Lmin, sustainable}, …]}

사용:
  pip install pandas numpy
  # 1) 데이터 다운 (둘 중 하나)
  #    AWS :  aws s3 sync --no-sign-request s3://physionet-open/treadmill-exercise-cardioresp/ ./physionet_data/
  #    wget:  wget -r -N -c -np -nH --cut-dirs=3 https://physionet.org/files/treadmill-exercise-cardioresp/1.0.1/ -P ./physionet_data/
  # 2) 실행 (repo 어디서 실행해도 같은 경로에 씀)
  python scripts/calibrate_hr.py [physionet_data_디렉터리]
"""
import argparse, glob, os, sys, json
import numpy as np, pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(REPO, "data", "synthetic_eva.json")

def resolve_data_dir():
    """physionet_data 위치를 인자 > 현재 디렉터리 > repo 루트 순으로 찾음."""
    cands = ([sys.argv[1]] if len(sys.argv) > 1 else []) + [
        "physionet_data", os.path.join(REPO, "physionet_data")]
    for c in cands:
        if os.path.isdir(c): return c
    return cands[0]

def find_col(cols, *keys):
    for c in cols:
        if any(k in c.lower() for k in keys): return c
    return None

def load_physionet(data_dir):
    files = glob.glob(os.path.join(data_dir, "**", "*.csv"), recursive=True)
    if not files:
        print(f"데이터 없음({data_dir}). 먼저 다운로드:")
        print("  aws s3 sync --no-sign-request s3://physionet-open/treadmill-exercise-cardioresp/ ./physionet_data/")
        return None
    rows = []
    for f in files:
        try: df = pd.read_csv(f)
        except Exception: continue
        hr, vo2 = find_col(df.columns,"hr","heart"), find_col(df.columns,"vo2")
        if not hr or not vo2: continue
        d = df[[hr,vo2]].apply(pd.to_numeric, errors="coerce").dropna()
        d = d[(d[vo2]>0) & (d[hr]>40) & (d[hr]<220)]
        if len(d) < 10: continue
        vo2max = d[vo2].quantile(0.95)                 # 개인 최대 근사
        rows.append(pd.DataFrame({"pctVO2": d[vo2]/vo2max, "HR": d[hr]}))
    if not rows:
        print("HR/VO2 컬럼 못 찾음 — 파일 구조 확인"); return None
    print(f"[로드] 테스트 {len(rows)}건, 샘플 {sum(len(r) for r in rows)}개")
    return pd.concat(rows, ignore_index=True), len(rows)

def calibrate(df):
    """1차 회귀로 HR = intercept + slope·%VO2 보정, R² 동반 산출."""
    d = df[(df.pctVO2>0.1) & (df.pctVO2<=1.2)]
    slope, intercept = np.polyfit(d.pctVO2, d.HR, 1)
    pred = intercept + slope*d.pctVO2
    ss_res = float(((d.HR - pred)**2).sum())
    ss_tot = float(((d.HR - d.HR.mean())**2).sum())
    r2 = 1 - ss_res/ss_tot
    print(f"[보정] HR = {intercept:.1f} + {slope:.1f}·%VO2   (실측 {len(d)}샘플, R2={r2:.2f})")
    print(f"  → 안정심박 ≈ {intercept:.0f} bpm, 최대 증가분 ≈ {slope:.0f} bpm")
    print(f"  (기존 데모값: 70 + 116·%VO2 — 실측과 비교해 교체)")
    return float(intercept), float(slope), float(r2), int(len(d))

# ── Pandolf (화성): %VO2 는 화성 중력 반영, 심박식은 중력과 무관하다고 가정 ──
GMARS = 0.38             # 화성 중력비
AEROBIC_CAP = 1.0        # sustainable 플래그 기준 = %VO2 1.0(VO2peak 도달) 초과 여부.
                         # 체력(W') 모델의 지속가능 임계 0.35와는 다른 기준임.

# 기본값 = 기존 상수. 인자를 주지 않으면 이전과 같은 결과가 나온다.
DEF_MASS, DEF_VO2PEAK, DEF_AGE, DEF_ETA = 80.0, 37.5, 34, 2.0


def build_profile(mass=DEF_MASS, vo2peak=DEF_VO2PEAK, age=DEF_AGE,
                  eta=DEF_ETA, height=None):
    """사람별 상수를 한 묶음으로 만든다.

    모델 체인에 실제로 들어가는 값은 네 개다.
      mass    : Pandolf 의 체중 항 M. 대사율에 직접 들어간다.
      vo2peak : 절대 최대산소섭취량 VO2abs = vo2peak * mass / 1000 (L/min).
                %VO2 의 분모이므로 같은 산소 소모율이라도 체력이 좋으면 강도가 낮게 나온다.
      age     : HRmax = 220 - age. 보정식의 외삽을 여기서 끊는다.
      eta     : 지형 계수. 레골리스를 모래로 근사해 2.0 을 기본값으로 둔다.

    키(height)는 Pandolf 식에 항이 없어 대사율에 들어가지 않는다. 받아 두는 것은
    BMI 로 입력 조합이 타당한지 점검하고 출력에 기록하기 위해서다. 키를 모델에
    넣으려면 열부하(체표면적)나 보폭 기반 속도 추정 같은 모델을 새로 붙여야 하고,
    그것은 이 저장소의 범위가 아니다.
    """
    prof = {"mass_kg": float(mass), "vo2peak_ml_kg_min": float(vo2peak),
            "age_yr": int(age), "eta_terrain": float(eta),
            "vo2abs_L_min": float(vo2peak) * float(mass) / 1000.0,
            "hrmax_bpm": 220 - int(age)}
    if height:
        h = float(height) / 100.0
        prof["height_cm"] = float(height)
        prof["bmi"] = round(float(mass) / (h * h), 1)
        prof["_height_note"] = "BMI 점검·기록용. Pandolf 대사율 식에는 들어가지 않는다"
        if not 15.0 <= prof["bmi"] <= 40.0:
            print(f"  [경고] BMI {prof['bmi']} — 체중·키 조합을 확인할 것")
    return prof


def pandolf(prof, L, v, G):
    """Pandolf 대사율 (W). L=하중kg, v=속도m/s, G=경사%."""
    M, eta = prof["mass_kg"], prof["eta_terrain"]
    return 1.5*M + 2*(M+L)*(L/M)**2 + eta*(M+L)*(1.5*v*v + 0.35*v*G*GMARS)

def generate(intercept, slope, r2, n_tests, n_samples, prof=None, out_path=None):
    prof = prof or build_profile()
    out_path = out_path or OUT_PATH
    plan = [(0,5,20),(10,12,20),(20,15,25),(30,5,25),(40,8,20),(50,2,15)]  # (분,경사°,무게kg)
    scenario=[]
    for t,sl,load in plan:
        G=np.tan(np.radians(sl))*100
        MW=pandolf(prof,load,1.0,G); o2=MW/348; pct=o2/prof["vo2abs_L_min"]
        HR=min(intercept+slope*pct, prof["hrmax_bpm"])
        scenario.append({"t_min":t,"slope_deg":sl,"load_kg":load,
                         "pctVO2":round(pct,2),"HR_bpm":round(HR),
                         "O2_Lmin":round(o2,2),"sustainable":bool(pct<=AEROBIC_CAP)})
        print(f"  t={t:>2}분 경사{sl:>2}° 하중{load}kg → 대사율 {MW:.0f}W · "
              f"%VO2 {pct:.2f} · HR {round(HR)} bpm · O2 {o2:.2f} L/min"
              f"{'' if pct<=AEROBIC_CAP else '  (지속 불가)'}")
    doc = {
        "_source": f"PhysioNet treadmill ({n_tests}건 검사, {n_samples:,}샘플) 실측 보정",
        "_model": f"HR = {intercept:.1f} + {slope:.1f}*pctVO2 (R2={r2:.2f}), HRmax cap {prof['hrmax_bpm']}",
        "_profile": prof,
        "_sustainable_def": f"pctVO2 <= {AEROBIC_CAP} (VO2peak 도달 여부). "
                            f"체력(W') 모델의 지속가능 임계 0.35와는 다른 기준",
        "scenario": scenario,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print(f"\n[합성] {len(scenario)}스텝 → {os.path.relpath(out_path, os.getcwd())} (실측 보정 기반 EVA 시계열)")

def parse_args(argv):
    ap = argparse.ArgumentParser(
        description="PhysioNet 실측으로 심박식을 보정하고, 사람별 상수로 EVA 시계열을 합성한다.")
    ap.add_argument("data_dir", nargs="?", default=None, help="PhysioNet 데이터 디렉터리")
    ap.add_argument("--mass", type=float, default=DEF_MASS, help=f"체중 kg (기본 {DEF_MASS})")
    ap.add_argument("--height", type=float, default=None,
                    help="키 cm. BMI 점검·기록용이며 대사율 식에는 들어가지 않는다")
    ap.add_argument("--age", type=int, default=DEF_AGE, help=f"나이. HRmax=220-나이 (기본 {DEF_AGE})")
    ap.add_argument("--vo2peak", type=float, default=DEF_VO2PEAK,
                    help=f"VO2peak ml/kg/min (기본 {DEF_VO2PEAK}, ISS 남성 평균)")
    ap.add_argument("--eta", type=float, default=DEF_ETA, help=f"지형 계수 (기본 {DEF_ETA}, 모래 근사)")
    ap.add_argument("--out", default=None, help="출력 JSON 경로. 개인 맞춤 실행은 기본 파일을 덮지 않게 따로 줄 것")
    return ap.parse_args(argv)


if __name__=="__main__":
    a = parse_args(sys.argv[1:])
    prof = build_profile(a.mass, a.vo2peak, a.age, a.eta, a.height)
    print(f"[프로필] 체중 {prof['mass_kg']}kg · VO2peak {prof['vo2peak_ml_kg_min']} "
          f"→ VO2abs {prof['vo2abs_L_min']:.2f} L/min · HRmax {prof['hrmax_bpm']} bpm "
          f"· 지형계수 {prof['eta_terrain']}"
          + (f" · BMI {prof['bmi']}" if "bmi" in prof else ""))
    loaded = load_physionet(a.data_dir or resolve_data_dir())
    if loaded is not None:
        df, n_tests = loaded
        i, sl, r2, n = calibrate(df)
        generate(i, sl, r2, n_tests, n, prof, a.out)
