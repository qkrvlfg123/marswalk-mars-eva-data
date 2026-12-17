#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""문서에 적힌 가중치 숫자가 산출물·공식과 맞는지 대조.

실행:  python scripts/check_numbers.py      (네트워크·추가 설치 불필요)

검사 항목
---------
1. README 가중치 표의 5줄(지표 키, 순위, ROC, RS)이 `data/weights.json` 과 같은지.
2. `data/weights.json` 의 w_roc·w_rs 가 ROC(Barron 1992)·RS(Stillwell 1981) 공식을
   순위에서 다시 계산한 값과 같은지. 숫자를 손으로 적어 둔 것이 아님을 확인합니다.
3. 각 가중치의 합이 1 인지(반올림 오차 허용).
4. README 가 쓰는 분모(S1 + S2 ROC 가중치 합)가 실제 합과 같은지.
5. 순위가 1..N 의 순열인지.

종료 코드 0 이면 전부 일치, 1 이면 어긋난 항목을 출력합니다.
"""
from __future__ import annotations

import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEIGHTS = os.path.join(REPO, "data", "weights.json")
README = os.path.join(REPO, "README.md")

ROW = re.compile(
    r"^\|\s*(S\d)[^|]*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|", re.M)
DENOM = re.compile(r"S1 과 S2 가중치 합\s*([\d.]+)")


def roc_weights(n):
    return [sum(1.0 / k for k in range(i, n + 1)) / n for i in range(1, n + 1)]


def rs_weights(n):
    denom = sum(n + 1 - j for j in range(1, n + 1))
    return [(n + 1 - i) / denom for i in range(1, n + 1)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with open(WEIGHTS, encoding="utf-8") as fh:
        data = json.load(fh)
    with open(README, encoding="utf-8") as fh:
        readme = fh.read()

    ind = data["indicators"]
    by_key = {d["key"]: d for d in ind}
    n = len(ind)
    bad = []

    # 5. 순위가 순열인지
    ranks = sorted(d["rank"] for d in ind)
    if ranks != list(range(1, n + 1)):
        bad.append(f"순위가 1..{n} 의 순열이 아닙니다: {ranks}")

    # 2. 공식 재계산
    roc, rs = roc_weights(n), rs_weights(n)
    for d in ind:
        if not (1 <= d["rank"] <= n):
            continue
        want_roc, want_rs = round(roc[d["rank"] - 1], 3), round(rs[d["rank"] - 1], 3)
        if round(d["w_roc"], 3) != want_roc:
            bad.append(f"{d['key']} w_roc: 저장값 {d['w_roc']} != 공식값 {want_roc}")
        if round(d["w_rs"], 3) != want_rs:
            bad.append(f"{d['key']} w_rs: 저장값 {d['w_rs']} != 공식값 {want_rs}")

    # 3. 합이 1
    for name in ("w_roc", "w_rs"):
        total = sum(d[name] for d in ind)
        if abs(total - 1.0) > 0.002:
            bad.append(f"{name} 합이 1 이 아닙니다: {round(total, 4)}")

    # 1. README 표 대조
    rows = ROW.findall(readme)
    if len(rows) != n:
        bad.append(f"README 가중치 표에서 {n}줄을 찾지 못했습니다 ({len(rows)}줄)")
    for key, rank, w_roc, w_rs in rows:
        d = by_key.get(key)
        if d is None:
            bad.append(f"README 에 있는 {key} 가 weights.json 에 없습니다")
            continue
        if int(rank) != d["rank"]:
            bad.append(f"{key} 순위: README {rank} != weights.json {d['rank']}")
        if float(w_roc) != round(d["w_roc"], 3):
            bad.append(f"{key} ROC: README {w_roc} != weights.json {round(d['w_roc'], 3)}")
        if float(w_rs) != round(d["w_rs"], 3):
            bad.append(f"{key} RS: README {w_rs} != weights.json {round(d['w_rs'], 3)}")

    # 4. 분모
    m = DENOM.search(readme)
    if not m:
        bad.append("README 에서 분모(S1 + S2 가중치 합) 문장을 찾지 못했습니다")
    else:
        want = round(by_key["S1"]["w_roc"] + by_key["S2"]["w_roc"], 3)
        if float(m.group(1)) != want:
            bad.append(f"분모: README {m.group(1)} != 실제 합 {want}")

    checks = n * 2 + 2 + len(rows) * 3 + 2
    if bad:
        print(f"어긋난 항목 {len(bad)}건 (검사 {checks}개)")
        for b in bad:
            print("  -", b)
        return 1
    print(f"가중치 숫자 {checks}개 항목 전부 일치 "
          f"(README 표 {len(rows)}줄, 공식 재계산, 합, 분모, 순위)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
