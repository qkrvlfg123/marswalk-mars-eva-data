#!/usr/bin/env python3
"""그림 안의 숫자를 데이터로 다시 계산해 대조합니다.

그림은 `scripts/make_figs.py` 가 데이터에서 그리지만, 그린 뒤에 데이터가 바뀌면
그림만 옛 값으로 남습니다. 이 검사는 두 가지를 봅니다.

  ① 재생성 일치 — 지금 커밋된 SVG 가 데이터에서 다시 그린 것과 바이트까지 같은가
  ② 숫자 대조  — SVG 글자 안의 수치가 격자·모델에서 다시 계산한 값과 같은가

실행
----
  python scripts/check_figs.py             # 대조
  python scripts/check_figs.py --selftest  # 이 검사가 틀린 그림을 잡는지 (역방향)

종료 코드는 어긋난 항목 수입니다. 0 이면 전부 일치.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

import make_figs  # noqa: E402  (경로를 넣은 뒤 불러옵니다)


def texts(svg: str) -> str:
    """SVG 의 <text> 안 글자만 모아 한 덩어리로 돌려줍니다."""
    out = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r"<text[^>]*>(.*?)</text>", svg)]
    return "\n".join(out).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")


def num(blob: str, pat: str, label: str, cast=int, flags=0):
    m = re.search(pat, blob, flags)
    if not m:
        raise LookupError(f"{label}: 그림에서 찾지 못함 — {pat}")
    return cast(m.group(1).replace(",", ""))


# ───────────────────────── 기대값 (데이터에서 다시 계산) ─────────────────────────
def expected() -> dict:
    import biomodel
    import gridgeo
    import path_integral
    import sortie_radius

    meta, cells = make_figs.load_grid()
    spots = make_figs.load_json("data/spots.json")
    eva = make_figs.load_json("data/synthetic_eva.json")
    a, bc, r2, cap = make_figs.hr_coeffs()

    e: dict = {}
    e["격자 칸 수"] = len(cells)
    sc = [c["score"] for c in cells]
    e["점수 최소"] = round(min(sc), 1)
    e["점수 평균"] = round(sum(sc) / len(sc), 1)
    e["점수 최대"] = round(max(sc))
    lo = 0.0
    for (hi, _col), lab in zip(make_figs.SCORE_BINS, make_figs.SCORE_LABELS):
        e[f"점수구간 {lab}"] = sum(1 for c in cells if lo <= c["score"] < hi)
        lo = hi
    for i, sp in enumerate(spots):
        cell = make_figs.nearest_cell(cells, sp["lon"], sp["lat"])
        e[f"핀{i + 1} 점수"] = round(float(cell["score"]), 1)

    e["교신 shadow"] = sum(1 for c in cells if c["comm"] == "shadow")
    e["교신 clear"] = sum(1 for c in cells if c["comm"] != "shadow")
    e["경사 13도 이상"] = sum(1 for c in cells if c["slope_deg"] >= 13.0)
    e["경사 최대"] = round(max(c["slope_deg"] for c in cells), 1)
    e["암석 최대"] = round(max(c["rock"] for c in cells), 2)

    prof = biomodel.build_profile()
    for slope in (0.0, 5.0, 10.0, 13.0):
        m = biomodel.step_metrics(prof, 20.0, 1.0, slope, hr_intercept=a, hr_slope=bc)
        k = f"{slope:.0f}°"
        e[f"체인 대사율 {k}"] = round(m["metabolic_W"])
        e[f"체인 산소 {k}"] = round(m["o2_L_min"], 2)
        e[f"체인 %VO2 {k}"] = round(m["pctVO2"], 2)
        e[f"체인 심박 {k}"] = round(m["hr_bpm"])
    e["반경 작업0분"] = round(sortie_radius.radius_m(prof, 20.0, 1.0, 0.0)[0])
    e["반경 작업180분"] = round(sortie_radius.radius_m(prof, 20.0, 1.0, 180.0)[0])

    for i, s in enumerate(eva["scenario"]):
        e[f"시계열{i} 심박"] = int(s["HR_bpm"])
        e[f"시계열{i} %VO2"] = round(float(s["pctVO2"]), 2)
    e["HRmax"] = round(cap)
    e["심박 절편"] = a
    e["심박 기울기"] = bc
    e["심박 R2"] = r2

    r_flat = sortie_radius.radius_m(prof, 20.0, 1.0, 180.0)[0]
    lat_cells = gridgeo.load_lattice()[0]
    e["평지 도달"] = sum(
        1 for c in lat_cells
        if biomodel.step_metrics(prof, 20.0, 1.0, c["slope_deg"])["sustainable"]
        and c["base_m"] <= r_flat)
    r = path_integral.run(prof, 20.0, 1.0, 180.0)
    e["경로적분 도달"] = r["ok"]
    e["경로적분 소모품"] = r["lock_cons"]
    e["경로적분 유산소"] = r["lock_aero"]
    e["경로적분 둘다"] = r["lock_both"]
    e["경로적분 끊김"] = r["blocked"]
    return e


# ───────────────────────── 실제값 (그림 글자에서 읽기) ─────────────────────────
def actual(figs: dict) -> dict:
    g: dict = {}
    b1 = texts(figs["fig1_score_grid.svg"])
    g["격자 칸 수"] = num(b1, r"기지 5 km 안 ([\d,]+)칸", "격자 칸 수")
    g["점수 최소"] = num(b1, r"최소 ([\d.]+) ·", "점수 최소", float)
    g["점수 평균"] = num(b1, r"평균 ([\d.]+) ·", "점수 평균", float)
    g["점수 최대"] = num(b1, r"최대 (\d+)\s*$", "점수 최대", flags=re.M)
    for lab in make_figs.SCORE_LABELS:
        g[f"점수구간 {lab}"] = num(b1, re.escape(lab) + r"점 · ([\d,]+)칸", f"구간 {lab}")
    for i in range(4):
        g[f"핀{i + 1} 점수"] = num(b1, rf"{i + 1}\. [^\n]*· ([\d.]+)점", f"핀{i + 1}",
                                  float)

    b2 = texts(figs["fig2_safety_layers.svg"])
    g["교신 shadow"] = num(b2, r"shadow ([\d,]+)칸", "shadow")
    g["교신 clear"] = num(b2, r"clear ([\d,]+)칸", "clear")
    g["경사 13도 이상"] = num(b2, r"13° 이상 ([\d,]+)칸", "유산소 한계 경사")
    g["경사 최대"] = num(b2, r"격자 최대 ([\d.]+)°", "경사 최대", float)
    g["암석 최대"] = num(b2, r"rock\) · 최대 ([\d.]+)", "암석 최대", float)

    b3 = texts(figs["fig3_biochain.svg"])
    rows = re.findall(r"^(\d+)°$", b3, re.M)
    vals = b3.split("\n")
    for slope in ("0", "5", "10", "13"):
        i = vals.index(f"{slope}°")
        g[f"체인 대사율 {slope}°"] = int(vals[i + 1].replace(",", ""))
        g[f"체인 산소 {slope}°"] = float(vals[i + 2])
        g[f"체인 %VO2 {slope}°"] = float(vals[i + 3])
        g[f"체인 심박 {slope}°"] = int(vals[i + 4])
    if len(rows) != 4:
        raise LookupError(f"체인 표의 행이 4개가 아님: {rows}")
    g["반경 작업0분"] = num(b3, r"작업 0분이면 ([\d,]+) m", "반경 0분")
    g["반경 작업180분"] = num(b3, r"180분이면 ([\d,]+) m", "반경 180분")

    b4 = texts(figs["fig4_eva_timeline.svg"])
    # 축 눈금도 세 자리라, 바로 아래에 "N분" 이 오는 줄만 데이터 점으로 봅니다.
    hrs = re.findall(r"^(\d{2,3})\n\d+분$", b4, re.M)
    pcts = re.findall(r"%VO₂ = ([\d.]+)", b4)
    if len(hrs) != 6:
        raise LookupError(f"시계열 심박 점이 6개가 아님: {hrs}")
    for i in range(6):
        g[f"시계열{i} 심박"] = int(hrs[i])
        g[f"시계열{i} %VO2"] = float(pcts[i])
    g["HRmax"] = num(b4, r"HRmax (\d+) bpm", "HRmax")

    b5 = texts(figs["fig5_hr_regression.svg"])
    g["심박 절편"] = num(b5, r"HR = ([\d.]+) \+", "절편", float)
    g["심박 기울기"] = num(b5, r"\+ ([\d.]+)·%VO₂", "기울기", float)
    g["심박 R2"] = num(b5, r"R² = ([\d.]+)", "R2", float)

    b6 = texts(figs["fig6_reach_compare.svg"])
    g["평지 도달"] = num(b6, r"반경 [\d,]+ m · 도달 ([\d,]+)칸", "평지 도달")
    g["경로적분 도달"] = num(b6, r"최소비용 경로 · 도달 ([\d,]+)칸", "경로 도달")
    lock = dict(re.findall(r"^(소모품|유산소|둘 다|경로 끊김)\n([\d,]+)칸", b6, re.M))
    for key, lab in (("경로적분 소모품", "소모품"), ("경로적분 유산소", "유산소"),
                     ("경로적분 둘다", "둘 다"), ("경로적분 끊김", "경로 끊김")):
        if lab not in lock:
            raise LookupError(f"{lab}: 잠김 막대를 찾지 못함")
        g[key] = int(lock[lab].replace(",", ""))
    return g


def compare(want: dict, got: dict, quiet=False) -> int:
    bad = 0
    if not quiet:
        print(f"{'항목':<22}{'그림':>12}{'재계산':>12}")
        print("-" * 46)
    for k in want:
        if k not in got:
            bad += 1
            if not quiet:
                print(f"{k:<22}{'없음':>12}{want[k]!s:>12}  ← 미달")
            continue
        a, b = got[k], want[k]
        same = (math.isclose(a, b, rel_tol=0, abs_tol=0.051)
                if isinstance(a, float) or isinstance(b, float) else a == b)
        if not same:
            bad += 1
        if not quiet:
            mark = "" if same else "  ← 어긋남"
            print(f"{k:<22}{a!s:>12}{b!s:>12}{mark}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description="그림 숫자 대조")
    ap.add_argument("--selftest", action="store_true",
                    help="틀린 그림을 넣어 이 검사가 잡는지 봅니다 (역방향)")
    args = ap.parse_args()

    figs = make_figs.build()
    disk = {}
    for name in figs:
        p = make_figs.FIGS / name
        disk[name] = p.read_text(encoding="utf-8") if p.exists() else ""

    if args.selftest:
        want = expected()
        base = compare(want, actual(figs), quiet=True)
        if base:
            print(f"FAIL — 흔들지 않은 그림에서 이미 {base}개가 어긋납니다.")
            return 1
        caught = 0
        cases = [
            ("fig1_score_grid.svg", "기지 5 km 안 3,067칸", "기지 5 km 안 3,066칸"),
            ("fig2_safety_layers.svg", "shadow 584칸", "shadow 585칸"),
            ("fig1_score_grid.svg", "델타 전선 · 80.9점", "델타 전선 · 81.9점"),
            ("fig3_biochain.svg", "180분이면 4,311 m", "180분이면 4,312 m"),
            ("fig4_eva_timeline.svg", "HRmax 186 bpm", "HRmax 187 bpm"),
            ("fig6_reach_compare.svg", "도달 1,100칸", "도달 1,101칸"),
        ]
        for name, old, new in cases:
            if old not in figs[name]:
                print(f"FAIL — 흔들 문구를 찾지 못함: {name} / {old}")
                return 1
            broken = dict(figs)
            broken[name] = figs[name].replace(old, new, 1)
            n = compare(want, actual(broken), quiet=True)
            ok = n > 0
            caught += 1 if ok else 0
            print(f"{'잡음' if ok else '놓침':>4}  {name}  {old} → {new}")
        print()
        missed = len(cases) - caught
        print(f"역방향 {len(cases)}가지 중 {caught}가지를 잡았습니다."
              if not missed else f"FAIL — {missed}가지를 놓쳤습니다.")
        return missed

    stale = [n for n in figs if figs[n] != disk[n]]
    bad = compare(expected(), actual(figs))
    print()
    if stale:
        print(f"FAIL — 커밋된 그림 {len(stale)}장이 데이터에서 다시 그린 것과 다릅니다: "
              + ", ".join(sorted(stale)))
        print("       python scripts/make_figs.py 로 다시 만들 것.")
    if bad:
        print(f"FAIL — 그림 숫자 {bad}개가 재계산과 어긋납니다.")
    if not stale and not bad:
        print(f"그림 6장 · 대조 항목 {len(expected())}개 전부 일치, 재생성 결과도 같습니다.")
    return bad + len(stale)


if __name__ == "__main__":
    raise SystemExit(main())
