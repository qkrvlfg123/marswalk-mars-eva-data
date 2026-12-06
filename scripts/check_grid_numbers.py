#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 의 격자·복귀·경로 적분 숫자를 다시 계산해 대조한다.

`check_numbers.py` 는 가중치 표만 본다. 이 스크립트는 복귀 반경·도달 칸·경로 적분
쪽 숫자를 본다. 원본 데이터 없이 `grid.geojson` 과 모델 상수만으로 수 초에 끝난다.

  python scripts/check_grid_numbers.py            # 대조
  python scripts/check_grid_numbers.py --reverse   # 반대 방향 시험
"""
from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from biomodel import build_profile                      # noqa: E402
from gridgeo import load_lattice                        # noqa: E402
import path_integral as PI                              # noqa: E402
from personal_grid import reachable                     # noqa: E402
from sortie_radius import grid_distances, radius_m      # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(REPO, "README.md")
LOAD, SPEED, STATION = 20.0, 1.0, 180.0
PROFILES = PI.PROFILES


def flat_cells():
    cells, _, _, _, _ = load_lattice()
    return [{"base_m": c["base_m"], "slope_deg": c["slope_deg"],
             "score": c["score"], "comm": c["comm"]} for c in cells]


def computed() -> dict:
    """README 에 적힌 값들을 코드로 다시 구한다."""
    cells, _, _, _, _ = load_lattice()
    d = grid_distances()
    prof = build_profile()
    fc = flat_cells()
    out = {}

    out["기지 거리 최대(m)"] = round(max(d))
    r180, _, _ = radius_m(prof, LOAD, SPEED, STATION)
    out["작업180분 반경(m)"] = round(r180)
    out["작업180분 잠김(칸)"] = sum(1 for x in d if x > r180)
    rsuit, _, _ = radius_m(prof, 68.0, SPEED, 0.0)
    out["수트포함 작업0분 반경(m)"] = round(rsuit)
    out["수트포함 작업0분 잠김(칸)"] = sum(1 for x in d if x > rsuit)

    lat = load_lattice()
    for labl, kw in PROFILES:
        p = build_profile(**kw)
        f = reachable(fc, p, LOAD, SPEED, STATION)
        g = PI.run(p, LOAD, SPEED, STATION, lat)
        out[f"평지 도달[{labl}]"] = f["ok"]
        out[f"경로적분 도달[{labl}]"] = g["ok"]

    base = PI.run(prof, LOAD, SPEED, STATION, lat)
    out["경로적분 소모품만 잠김(칸)"] = base["lock_cons"]
    out["경로적분 유산소만 잠김(칸)"] = base["lock_aero"]
    out["경로적분 둘다 잠김(칸)"] = base["lock_both"]
    out["경로적분 경로끊김(칸)"] = base["blocked"]
    # 점검표 4·5·7 행. 고도를 넣은 뒤 이 세 줄이 옛 값으로 남아 대조를 빠져나갔다.
    for ld in (10.0, 30.0, 40.0):
        out[f"경로적분 하중{ld:.0f}kg(칸)"] = PI.run(prof, ld, SPEED, STATION, lat)["ok"]
    for st in (0.0, 120.0, 300.0):
        out[f"경로적분 작업{st:.0f}분(칸)"] = PI.run(prof, LOAD, SPEED, st, lat)["ok"]
    _rc = PI.ROCK_COEF                      # 검증 [7] 과 같은 방식으로 규칙을 끈다
    try:
        PI.ROCK_COEF = 0.0
        out["경로적분 암석규칙끔(칸)"] = PI.run(prof, LOAD, SPEED, STATION, lat)["ok"]
    finally:
        PI.ROCK_COEF = _rc
    ds = sorted(a["dist_m"] for _, a, _ in base["ok_list"])
    out["도달칸 경로길이 최대(m)"] = round(max(ds))
    out["도달칸 경로길이 중앙값(m)"] = round(ds[len(ds) // 2])
    out["도달칸 최대경사(도)"] = round(max(a["max_slope"] for _, a, _ in base["ok_list"]), 1)

    ev = [c["elev_m"] for c in cells if c.get("elev_m") is not None]
    out["격자 고도 기복(m)"] = round(max(ev) - min(ev))
    out["격자 경사 최대(도)"] = round(max(c["slope_deg"] for c in cells), 1)
    out["격자 암석 최대"] = round(max(c["rock"] for c in cells), 2)
    out["격자 칸 수"] = len(cells)
    return out


def expected_from_readme(text: str) -> dict:
    """README 본문에서 같은 값들을 뽑는다."""
    def num(pat, cast=int, label=""):
        m = re.search(pat, text)
        if not m:
            raise LookupError(f"README 에서 찾지 못함: {label or pat}")
        return cast(m.group(1).replace(",", ""))

    e = {}
    e["기지 거리 최대(m)"] = num(r"기지 거리 최대 ([\d,]+) m", label="기지 거리 최대")
    e["작업180분 반경(m)"] = num(r"작업 180분이면 ([\d,]+) m 로 줄어", label="작업180분 반경")
    e["작업180분 잠김(칸)"] = num(r"작업 180분이면 [\d,]+ m 로 줄어 \*\*([\d,]+)칸", label="작업180분 잠김")
    e["수트포함 작업0분 반경(m)"] = num(r"작업 0분에서도 ([\d,]+) m 로", label="수트 반경")
    e["수트포함 작업0분 잠김(칸)"] = num(r"작업 0분에서도 [\d,]+ m 로 ([\d,]+)칸", label="수트 잠김")

    # 개인 프로필 표: | 라벨 | %VO2 | 반경 | **N칸 (p%)** | M칸 |
    for labl, _ in PROFILES:
        key = re.escape(labl.replace("80kg·", "80kg · ").replace("55kg·", "55kg · ")
                        .replace("95kg·", "95kg · ").replace("34세·", "34세 · ")
                        .replace("28세·", "28세 · ").replace("45세·", "45세 · "))
        m = re.search(r"\| *" + key + r" *\| [\d.]+ \| [\d,]+ m \| \*\*([\d,]+)칸", text)
        if not m:
            raise LookupError(f"README 평지 표에서 찾지 못함: {labl}")
        e[f"평지 도달[{labl}]"] = int(m.group(1).replace(",", ""))
        m2 = re.search(r"\| *" + key + r" *\| ([\d,]+)칸 \| \*\*([\d,]+)칸\*\*", text)
        if not m2:
            raise LookupError(f"README 경로 적분 표에서 찾지 못함: {labl}")
        e[f"경로적분 도달[{labl}]"] = int(m2.group(2).replace(",", ""))

    e["경로적분 소모품만 잠김(칸)"] = num(r"소모품으로만 ([\d,]+)칸", label="소모품만")
    e["경로적분 유산소만 잠김(칸)"] = num(r"한계로만 ([\d,]+)칸", label="유산소만")
    e["경로적분 둘다 잠김(칸)"] = num(r"둘 다 ([\d,]+)칸", label="둘다")
    e["경로적분 경로끊김(칸)"] = num(r"경로가 끊겨 못 가는 칸은 ([\d,]+)개", label="경로끊김")
    # 점검표 4·5·7 행. 같은 문구의 표가 둘 있다 — 평지 가정(personal_grid, 8항목)과
    # 경로 적분(11항목). 뒤쪽 표만 봐야 하므로 "경로 적분이 평지 가정보다" 행 뒤로 자른다.
    cut = text.find("경로 적분이 평지 가정보다")
    tail = text[cut:] if cut >= 0 else ""
    m4 = re.search(r"하중을 늘리면 도달 칸이 줄어드는가 \| ([\d,]+) → ([\d,]+) → ([\d,]+) → ([\d,]+)", tail)
    if m4:
        for ld, g in zip((10, 20, 30, 40), m4.groups()):
            if ld == 20:
                continue                      # 기본값은 위에서 이미 대조한다
            e[f"경로적분 하중{ld}kg(칸)"] = int(g.replace(",", ""))
    m5 = re.search(r"작업 시간을 늘리면 도달 칸이 줄어드는가 \| ([\d,]+) → ([\d,]+) → ([\d,]+) → ([\d,]+)", tail)
    if m5:
        for st, g in zip((0, 120, 180, 300), m5.groups()):
            if st == 180:
                continue
            e[f"경로적분 작업{st}분(칸)"] = int(g.replace(",", ""))
    m7 = re.search(r"암석 규칙을 끄면 도달 칸이 늘어나는가 \| ([\d,]+) ≥ ([\d,]+)", tail)
    if m7:
        e["경로적분 암석규칙끔(칸)"] = int(m7.group(1).replace(",", ""))
    e["도달칸 경로길이 최대(m)"] = num(r"길이는 최대 ([\d,]+) m", label="경로길이 최대")
    e["도달칸 경로길이 중앙값(m)"] = num(r"중앙값 ([\d,]+) m 이고, 지나는", label="경로길이 중앙값")
    e["도달칸 최대경사(도)"] = num(r"지나는 최대 경사는 ([\d.]+)°", float, "도달칸 최대경사")
    e["격자 고도 기복(m)"] = num(r"기복 ([\d,]+) m", label="고도 기복")
    e["격자 경사 최대(도)"] = num(r"경사는 최대 \*\*([\d.]+)°\*\*", float, "격자 경사 최대")
    e["격자 암석 최대"] = num(r"암석도\s*\n?\s*최대 ([\d.]+) 라", float, "격자 암석 최대")
    e["격자 칸 수"] = num(r"격자 ([\d,]+)칸 기준이다", label="격자 칸 수")
    return e


def run(reverse: bool) -> int:
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    got = computed()
    try:
        want = expected_from_readme(text)
    except LookupError as exc:
        print(f"FAIL  {exc}")
        return 1

    if reverse:
        # 반대 방향 시험 — README 숫자를 일부러 틀리게 바꾸면 잡아내야 한다
        broken = text.replace("**782칸(25.5%)**", "**999칸(25.5%)**", 1)
        if broken == text:
            print("FAIL  반대 방향 시험용 문장을 찾지 못했다")
            return 1
        w2 = expected_from_readme(broken)
        caught = w2["작업180분 잠김(칸)"] != got["작업180분 잠김(칸)"]
        print(f"반대 방향 시험 — 782칸을 999칸으로 바꿔 넣으면 "
              f"{'잡아낸다' if caught else '못 잡는다'} → {'PASS' if caught else 'FAIL'}")
        return 0 if caught else 1

    bad = []
    print(f"{'항목':<34}{'README':>12}{'재계산':>12}")
    print("-" * 60)
    for k in want:
        w, g = want[k], got[k]
        same = abs(w - g) < 1e-9 if isinstance(w, float) else w == g
        mark = "" if same else "   ← 불일치"
        print(f"{k:<34}{w:>12,}{g:>12,}{mark}")
        if not same:
            bad.append(f"{k}: README {w} != 재계산 {g}")
    print()
    if bad:
        for b in bad:
            print(f"FAIL  {b}")
        return 1
    print(f"격자·복귀·경로 적분 숫자 {len(want)}개 항목 전부 일치 "
          f"(README 본문·표 2개를 grid.geojson 과 모델 상수로 재계산)")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="README 격자·경로 숫자 대조")
    ap.add_argument("--reverse", action="store_true", help="반대 방향 시험")
    raise SystemExit(run(ap.parse_args().reverse))
