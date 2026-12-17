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
import argparse, glob, os, re, sys, json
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

def pick_version_dir(data_dir):
    """같은 자료의 버전 폴더가 여러 개면 가장 높은 버전만 씁니다.

    PhysioNet 자료를 1.0.0 과 1.0.1 두 폴더로 받아 두면 glob 이 둘을 다 읽어 같은 검사를
    두 번 셉니다. 표본이 2배가 되고 검사 건수도 2배가 됩니다. 두 버전의 test_measure.csv 는
    HR·VO2 열에 대해 같은 결과를 주지만(2026-12-07 확인: 둘 다 992건·567,793샘플·
    HR = 70.5 + 113.2·%VO2·R2=0.77), 그렇더라도 한쪽만 씁니다.
    """
    subs = [d for d in sorted(os.listdir(data_dir))
            if os.path.isdir(os.path.join(data_dir, d)) and re.fullmatch(r'[0-9]+(\.[0-9]+)*', d)]
    if len(subs) <= 1:
        return data_dir, None
    newest = max(subs, key=lambda d: [int(x) for x in d.split('.')])
    return os.path.join(data_dir, newest), newest


def load_physionet(data_dir):
    """실측을 읽어 (pctVO2, HR) 표를 만듭니다. %VO2 는 검사별 VO2max 로 나눕니다.

    검사 단위를 파일 단위로 보지 않습니다. PhysioNet 트레드밀 자료는 검사 992건이
    test_measure.csv 한 파일에 모여 있고 ID_test 열로 구분됩니다. 파일 하나를 검사 1건으로
    보면 전체에서 VO2max 를 한 번만 잡아 사람별 정규화가 사라지고, R2 가 0.77 에서
    0.58 로 떨어집니다(2026-12-07 확인). 검사 번호 열이 있으면 그것으로 묶고, 없으면
    파일 하나를 검사 1건으로 봅니다 - 검사별 파일로 받은 경우를 위해서입니다.
    """
    data_dir, version = pick_version_dir(data_dir)
    if version:
        print(f"[버전] 버전 폴더가 여러 개여서 {version} 만 사용(같은 검사를 두 번 세지 않게)")
    files = sorted(glob.glob(os.path.join(data_dir, "**", "*.csv"), recursive=True))
    if not files:
        print(f"데이터 없음({data_dir}). 먼저 다운로드:")
        print("  aws s3 sync --no-sign-request s3://physionet-open/treadmill-exercise-cardioresp/ ./physionet_data/")
        return None
    rows, n_seen, n_short = [], 0, 0
    for f in files:
        try:
            df = pd.read_csv(f)
        except Exception:
            continue
        hr, vo2 = find_col(df.columns, "hr", "heart"), find_col(df.columns, "vo2")
        if not hr or not vo2:
            continue
        tid = find_col(df.columns, "id_test", "test_id")   # 검사 번호 열
        groups = df.groupby(tid, sort=True) if tid else [(os.path.basename(f), df)]
        for _, g in groups:
            n_seen += 1
            d = g[[hr, vo2]].apply(pd.to_numeric, errors='coerce').dropna()
            d = d[(d[vo2] > 0) & (d[hr] > 40) & (d[hr] < 220)]
            if len(d) < 10:
                n_short += 1
                continue
            vo2max = d[vo2].quantile(0.95)             # 그 검사의 개인 최대 근사
            rows.append(pd.DataFrame({"pctVO2": d[vo2] / vo2max, "HR": d[hr]}))
    if not rows:
        print("HR/VO2 컬럼 못 찾음 — 파일 구조 확인")
        return None
    print(f"[로드] 검사 {n_seen}건 중 10샘플 이상인 {len(rows)}건 사용"
          f"(10샘플 미만 {n_short}건 제외), 샘플 {sum(len(r) for r in rows):,}개")
    return pd.concat(rows, ignore_index=True), (len(rows), n_seen)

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

# ── 생체 모델은 biomodel.py 한 곳에만 둡니다 (sortie_radius.py 와 공유) ──
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from biomodel import (AEROBIC_CAP, DEF_AGE, DEF_ETA, DEF_MASS,  # noqa: E402
                      DEF_VO2PEAK, GMARS, build_profile, grade_pct,
                      pandolf, profile_warnings)
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass


def generate(intercept, slope, r2, n_used, n_seen, n_samples, prof=None, out_path=None):
    prof = prof or build_profile()
    out_path = out_path or OUT_PATH
    plan = [(0,5,20),(10,12,20),(20,15,25),(30,5,25),(40,8,20),(50,2,15)]  # (분,경사°,무게kg)
    scenario=[]
    for t,sl,load in plan:
        G=grade_pct(sl)
        MW=pandolf(prof,load,1.0,G); o2=MW/348; pct=o2/prof["vo2abs_L_min"]
        HR=min(intercept+slope*pct, prof["hrmax_bpm"])
        scenario.append({"t_min":t,"slope_deg":sl,"load_kg":load,
                         "pctVO2":round(pct,2),"HR_bpm":round(HR),
                         "O2_Lmin":round(o2,2),"sustainable":bool(pct<=AEROBIC_CAP)})
        print(f"  t={t:>2}분 경사{sl:>2}° 하중{load}kg → 대사율 {MW:.0f}W · "
              f"%VO2 {pct:.2f} · HR {round(HR)} bpm · O2 {o2:.2f} L/min"
              f"{'' if pct<=AEROBIC_CAP else '  (지속 불가)'}")
    doc = {
        "_source": f"PhysioNet treadmill (검사 {n_seen}건 중 10샘플 이상인 {n_used}건 사용, {n_samples:,}샘플) 실측 보정. %VO2 는 검사별 VO2max 로 정규화",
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
        description="PhysioNet 실측으로 심박식을 보정하고, 사람별 상수로 EVA 시계열을 합성합니다.")
    ap.add_argument("data_dir", nargs="?", default=None, help="PhysioNet 데이터 디렉터리")
    ap.add_argument("--mass", type=float, default=DEF_MASS, help=f"체중 kg (기본 {DEF_MASS})")
    ap.add_argument("--height", type=float, default=None,
                    help="키 cm. BMI 점검·기록용이며 대사율 식에는 들어가지 않습니다")
    ap.add_argument("--age", type=int, default=DEF_AGE, help=f"나이. HRmax=220-나이 (기본 {DEF_AGE})")
    ap.add_argument("--vo2peak", type=float, default=DEF_VO2PEAK,
                    help=f"VO2peak ml/kg/min (기본 {DEF_VO2PEAK}, ISS 남성 평균)")
    ap.add_argument("--eta", type=float, default=DEF_ETA, help=f"지형 계수 (기본 {DEF_ETA}, 모래 근사)")
    ap.add_argument("--out", default=None, help="출력 JSON 경로. 개인 맞춤 실행은 기본 파일을 덮지 않게 따로 줄 것")
    return ap.parse_args(argv)


if __name__=="__main__":
    a = parse_args(sys.argv[1:])
    prof = build_profile(a.mass, a.vo2peak, a.age, a.eta, a.height)
    for w in profile_warnings(prof):
        print(f"  [경고] {w}")
    print(f"[프로필] 체중 {prof['mass_kg']}kg · VO2peak {prof['vo2peak_ml_kg_min']} "
          f"→ VO2abs {prof['vo2abs_L_min']:.2f} L/min · HRmax {prof['hrmax_bpm']} bpm "
          f"· 지형계수 {prof['eta_terrain']}"
          + (f" · BMI {prof['bmi']}" if "bmi" in prof else ""))
    loaded = load_physionet(a.data_dir or resolve_data_dir())
    if loaded is not None:
        df, (n_used, n_seen) = loaded
        i, sl, r2, n = calibrate(df)
        generate(i, sl, r2, n_used, n_seen, n, prof, a.out)
