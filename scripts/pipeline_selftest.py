#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""검증 도구의 역방향 시험.

    python scripts/pipeline_selftest.py       (네트워크·추가 설치 불필요)

검증 도구가 "통과"를 출력한다는 사실만으로는 그 도구가 무엇을 실제로 막고 있는지 알 수 없습니다.
이 스크립트는 추적 중인 파일 전부를 임시 폴더로 복사해 한 곳씩 일부러 어긋나게 바꾸고,
두 검증 도구를 그대로 돌려 **어긋남이 보고되는지**(종료 코드 0 이 아닌지) 확인합니다.

  - `scripts/check_numbers.py`        문서 숫자 대조
  - `scripts/run_pipeline.py --verify` 재실행 후 산출물 해시 비교

보고되지 않는 변경은 검증이 덮지 못하는 범위이므로 근거와 함께 표에 남깁니다.
원본 파일은 바꾸지 않습니다. 각 사례는 임시 폴더에서만 적용됩니다.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# --------------------------------------------------------------------- 바꾸는 방법

def patch(tmp, rel, old, new):
    path = os.path.join(tmp, rel.replace("/", os.sep))
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    assert src.count(old) == 1, f"{rel}: 바꿀 대상이 1개가 아닙니다 ({src.count(old)}개)"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(src.replace(old, new))


def edit_weights(tmp, fn):
    path = os.path.join(tmp, "data", "weights.json")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    fn(data)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def m_readme_roc(tmp):
    """README 표의 S1 ROC 가중치를 0.457 에서 0.500 으로 바꿉니다."""
    patch(tmp, "README.md",
          "| S1 함수/점토광물 | 1 | 0.457 | 0.333 |",
          "| S1 함수/점토광물 | 1 | 0.500 | 0.333 |")


def m_readme_denominator(tmp):
    """README 가 쓰는 분모 0.714 를 0.700 으로 바꿉니다."""
    patch(tmp, "README.md", "S1 과 S2 가중치 합 0.714", "S1 과 S2 가중치 합 0.700")


def m_weights_value(tmp):
    """산출물의 S2 ROC 가중치를 한 값 바꿉니다."""
    def fix(data):
        d = next(x for x in data["indicators"] if x["key"] == "S2")
        d["w_roc"] = round(d["w_roc"] + 0.05, 3)
    edit_weights(tmp, fix)


def m_rank_swap(tmp):
    """지표 두 개의 순위를 맞바꾼다(숫자는 그대로 두어 공식과 어긋나게 합니다)."""
    def fix(data):
        a = next(x for x in data["indicators"] if x["key"] == "S1")
        b = next(x for x in data["indicators"] if x["key"] == "S2")
        a["rank"], b["rank"] = b["rank"], a["rank"]
    edit_weights(tmp, fix)


def m_generator_rounding(tmp):
    """가중치 생성기의 반올림 자리수를 3 에서 2 로 바꿉니다."""
    patch(tmp, "scripts/gen_biosignature.py", "    return round(x, 3)", "    return round(x, 2)")


def m_declared_output(tmp):
    """파이프라인이 선언한 산출물 경로를 실제로 만들지 않는 이름으로 바꿉니다."""
    patch(tmp, "scripts/run_pipeline.py",
          'outputs=["data/weights.json"],',
          'outputs=["data/weights_other.json"],')


def m_skipped_stage_output(tmp):
    """원본 데이터가 없어 건너뛰는 단계의 산출물(synthetic_eva.json)을 바꿉니다."""
    path = os.path.join(tmp, "data", "synthetic_eva.json")
    with open(path, "r", encoding="utf-8") as fh:
        src = fh.read()
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(src + "\n// 역방향 시험용 변경\n")


def m_repo_only_stage_output(tmp):
    """저장소 안 입력만으로 돌 수 있는 단계(s5)의 산출물(grid.js)을 바꿉니다."""
    path = os.path.join(tmp, "grid.js")
    with open(path, "r", encoding="utf-8") as fh:
        src = fh.read()
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(src + "// 역방향 시험용 변경" + chr(10))


def m_output_deleted(tmp):
    """산출물 파일을 지웁니다."""
    os.remove(os.path.join(tmp, "data", "weights.json"))


# (ID, 바꾼 내용, 적용 함수, 기대)
CASES = [
    ("R01", "README 표의 ROC 가중치 한 칸", m_readme_roc, "잡힘"),
    ("R02", "README 분모 0.714 → 0.700", m_readme_denominator, "잡힘"),
    ("R03", "산출물의 ROC 가중치 한 값", m_weights_value, "잡힘"),
    ("R04", "지표 두 개의 순위 교환", m_rank_swap, "잡힘"),
    ("R05", "생성기 반올림 자리수 3 → 2", m_generator_rounding, "잡힘"),
    ("R06", "선언한 산출물 경로를 딴 이름으로", m_declared_output, "잡힘"),
    ("R07", "건너뛰는 단계의 산출물 변경", m_skipped_stage_output, "덮이지 않음"),
    ("R09", "저장소 안 입력만 쓰는 단계의 산출물 변경", m_repo_only_stage_output, "잡힘"),
    ("R08", "산출물 파일 삭제", m_output_deleted, "잡힘"),
]

# 기대를 그렇게 둔 사례의 근거.
#
# R07 (건너뛰는 단계의 산출물) - 검증이 덮지 못하는 범위.
#   synthetic_eva.json·s2_jezero.tif 는 저장소에 없는 원본 데이터(PhysioNet, SIM 3464)에서
#   만들어집니다. 원본이 없으면 재실행이 불가능하므로 해시 비교 대상이 아닙니다. 이 산출물을
#   손으로 고쳐도 검증은 통과합니다. 덮으려면 원본을 받아 둔 환경에서 `--verify` 또는
#   `scripts/repro_check.py --raw <원본폴더>` 를 돌려야 합니다.
#
# R09 (저장소 안 입력만 쓰는 단계의 산출물) - R07 과 갈리는 지점.
#   grid.js 는 s5 단계(scripts/add_s5.py)가 grid.geojson 과 data/m20_waypoints.json 만으로
#   다시 만들 수 있습니다. 둘 다 저장소에 있으므로 이 단계는 건너뛰지 않고, grid.js 를 손으로
#   고치면 해시 비교에서 잡힙니다. 같은 "산출물 변경" 이라도 원본 의존 여부에 따라 덮는 범위가
#   달라진다는 것을 두 사례로 나눠 둡니다.
#
# R08 (산출물 삭제) - 두 도구의 역할이 갈리는 지점.
#   `check_numbers.py` 가 먼저 돌아 파일이 없다는 것을 보고합니다. 반면
#   `run_pipeline.py --verify` 는 없는 산출물을 "신규 생성" 으로 처리해 다시 만들므로
#   삭제를 어긋남으로 보지 않습니다(없으면 만드는 것이 러너의 목적). 삭제가 잡히는 것은
#   문서 대조 쪽 덕분입니다.


# --------------------------------------------------------------------- 실행

def tracked_files():
    # 아직 커밋하지 않은 파일(이 스크립트 자신, 새 검증 도구)도 복사 대상에 넣습니다.
    r = subprocess.run(["git", "-C", REPO, "ls-files", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0 and r.stdout.strip():
        return [f for f in r.stdout.splitlines() if f.strip()]
    skip = {".git", "__pycache__", "node_modules", ".venv"}
    out = []
    for base, dirs, files in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            out.append(os.path.relpath(os.path.join(base, f), REPO).replace("\\", "/"))
    return out


def make_copy(files):
    tmp = tempfile.mkdtemp(prefix="marswalk_selftest_")
    for rel in files:
        src = os.path.join(REPO, rel)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(tmp, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    return tmp


def run_tool(tmp, args):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable] + args, cwd=tmp, env=env, timeout=600,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def run_checks(tmp):
    """두 검증 도구를 돌려 (어긋남을 보고한 도구 목록) 을 돌려줍니다."""
    reported = []
    rc, out = run_tool(tmp, [os.path.join("scripts", "check_numbers.py")])
    if rc != 0:
        reported.append("check_numbers")
    rc, out = run_tool(tmp, [os.path.join("scripts", "run_pipeline.py"), "--verify"])
    if rc != 0:
        reported.append("run_pipeline --verify")
    elif "재실행 결과 변경됨" in out or "산출물 누락" in out:
        reported.append("run_pipeline --verify")
    return reported


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    files = tracked_files()
    base = make_copy(files)
    try:
        reported = run_checks(base)
        if reported:
            print("바꾸지 않은 상태에서 이미 어긋남이 보고된다:", reported)
            return 1
    finally:
        shutil.rmtree(base, ignore_errors=True)

    rows = []
    for cid, desc, mutate, expect in CASES:
        tmp = make_copy(files)
        try:
            mutate(tmp)
            reported = run_checks(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        rows.append((cid, desc, expect, "잡힘" if reported else "덮이지 않음",
                     ", ".join(reported) or "-"))

    width = max(len(d) for _, d, *_ in rows)
    print("검증 도구 역방향 시험: 일부러 어긋나게 바꿨을 때의 결과\n")
    print(f"{'ID':4s} {'바꾼 내용':{width}s} {'기대':10s} {'관측':10s} 보고한 도구")
    for cid, desc, expect, got, who in rows:
        print(f"{cid:4s} {desc:{width}s} {expect:10s} {got:10s} {who}")

    wrong = [r for r in rows if r[2] != r[3]]
    caught = sum(1 for r in rows if r[3] == "잡힘")
    print(f"\n{len(rows)}개 중 {caught}개를 검증이 잡아냈습니다. 기대와 다른 사례 {len(wrong)}개.")
    for cid, desc, expect, got, _ in wrong:
        print(f"  - {cid} {desc}: 기대 {expect}, 관측 {got}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
