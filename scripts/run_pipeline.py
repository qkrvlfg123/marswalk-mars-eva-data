#!/usr/bin/env python3
"""데이터 파이프라인 러너 — 4단계 산출물 의존 관계를 선언하고 순서대로 실행.

단계 정의는 아래 STAGES 하나에 모아 둠. 각 단계는 원본 입력(저장소에 포함하지
않는 대용량 공개 데이터), 중간 산출물 입력, 산출물을 선언하며, 러너가 다음을 처리.

  · 원본 입력이 없는 단계는 받는 방법을 출력하고 건너뜀
  · 산출물이 입력보다 최신이면 건너뜀(--force 로 무시)
  · 산출물이 선언과 다르게 생성되지 않으면 실패로 처리
  · --verify 는 실행 전후 산출물 해시를 비교해 재현 여부를 보고

사용법
  python scripts/run_pipeline.py --check     상태만 출력(실행 없음)
  python scripts/run_pipeline.py --dry-run   실행 계획만 출력
  python scripts/run_pipeline.py             실행 가능한 단계 전부 실행
  python scripts/run_pipeline.py --only weights
  python scripts/run_pipeline.py --verify    재현성 확인(해시 비교)
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Stage:
    def __init__(self, name, title, script, args=None, raw=None, needs=None,
                 outputs=None, raw_hint=""):
        self.name = name
        self.title = title
        self.script = script
        self.args = args or []
        self.raw = raw or []           # 저장소에 없는 공개 원본 데이터
        self.needs = needs or []       # 앞 단계 산출물
        self.outputs = outputs or []
        self.raw_hint = raw_hint


STAGES = [
    Stage(
        name="weights",
        title="생명점수 가중치 생성",
        script="scripts/gen_biosignature.py",
        outputs=["data/weights.json"],
    ),
    Stage(
        name="hr",
        title="심박식 보정 → EVA 합성 시계열",
        script="scripts/calibrate_hr.py",
        raw=["physionet_data"],
        outputs=["data/synthetic_eva.json"],
        raw_hint=("PhysioNet treadmill-exercise-cardioresp 를 physionet_data/ 로 받음.\n"
                  "      aws s3 sync --no-sign-request "
                  "s3://physionet-open/treadmill-exercise-cardioresp/ ./physionet_data/"),
    ),
    Stage(
        name="s2",
        title="지질맵 래스터화(S2 점수)",
        script="scripts/make_s2.py",
        raw=["sim3464_extract/sim3464_JezeroNili_FINAL/Geodatabase/Nili.gdb"],
        outputs=["data/s2_jezero.tif"],
        raw_hint=("USGS SIM3464 (Jezero/Nili 지질맵) 압축을 풀어 sim3464_extract/ 에 둠.\n"
                  "      https://pubs.usgs.gov/sim/3464/"),
    ),
    Stage(
        name="grid",
        title="격자 생성(경사·교신·S1·S2·rock 채움)",
        script="scripts/build_grid.py",
        args=["--dem", "jezero_dem.tif", "--weights", "data/weights.json",
              "--crism", "zenodo_5575824/jezeroFinal.tif",
              "--geo", "data/s2_jezero.tif", "--geo-scored",
              "--rock", "zenodo_4931348/Jezero_Thermal_Inertia_v1.tiff",
              "--out", "grid.js", "--clip-km", "5", "--cell-px", "8",
              "--antenna-h", "15"],
        raw=["jezero_dem.tif", "zenodo_5575824/jezeroFinal.tif",
             "zenodo_4931348/Jezero_Thermal_Inertia_v1.tiff"],
        needs=["data/weights.json", "data/s2_jezero.tif"],
        outputs=["grid.js", "grid.geojson"],
        raw_hint=("CTX/HiRISE DEM 을 jezero_dem.tif 로, CRISM 광물맵(Zenodo 5575824)과 "
                  "THEMIS 열관성(Zenodo 4931348)을 각 zenodo_* 폴더로 저장. 경로는 "
                  "docs/6_raw_downloads.md, docs/9_verification_status.md 참고."),
    ),
    Stage(
        name="s5",
        title="S5(로버 근접) 투입과 점수 재계산",
        script="scripts/add_s5.py",
        needs=["grid.geojson", "data/m20_waypoints.json"],
        outputs=["grid.js", "grid.geojson"],
    ),
]


def rel(path):
    return os.path.join(REPO, path)


def exists(path):
    return os.path.exists(rel(path))


def mtime(path):
    try:
        return os.path.getmtime(rel(path))
    except OSError:
        return 0.0


def sha256(path):
    h = hashlib.sha256()
    try:
        with open(rel(path), "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


def stale(stage):
    """산출물이 입력보다 오래됐는지 여부."""
    outs = [o for o in stage.outputs if exists(o)]
    if len(outs) != len(stage.outputs):
        return True
    newest_in = max([mtime(p) for p in stage.raw + stage.needs] + [0.0])
    oldest_out = min(mtime(o) for o in outs)
    return newest_in > oldest_out


def missing_raw(stage):
    return [p for p in stage.raw if not exists(p)]


def missing_needs(stage):
    return [p for p in stage.needs if not exists(p)]


def status_rows():
    rows = []
    for s in STAGES:
        mr, mn = missing_raw(s), missing_needs(s)
        if mr:
            state = "원본 없음"
        elif mn:
            state = "앞 단계 산출물 없음"
        elif stale(s):
            state = "실행 필요"
        else:
            state = "최신"
        rows.append((s, state, mr, mn))
    return rows


def print_status():
    print("단계 상태")
    print("-" * 72)
    for s, state, mr, mn in status_rows():
        outs = " ".join(("O" if exists(o) else "X") + " " + o for o in s.outputs)
        print(f"  {s.name:<8} {state:<22} {s.title}")
        print(f"           산출물: {outs}")
        if mr:
            print(f"           없는 원본: {', '.join(mr)}")
        if mn:
            print(f"           없는 입력: {', '.join(mn)}")
    print("-" * 72)


def run_stage(stage, verify=False):
    before = {o: sha256(o) for o in stage.outputs} if verify else {}
    cmd = [sys.executable, rel(stage.script)] + stage.args
    print(f"\n[{stage.name}] 실행: {' '.join([os.path.basename(cmd[1])] + stage.args)}")
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=REPO)
    took = time.time() - t0

    if proc.returncode != 0:
        print(f"[{stage.name}] 실패 (종료 코드 {proc.returncode}, {took:.1f}초)")
        return "fail"

    produced = [o for o in stage.outputs if exists(o)]
    if len(produced) != len(stage.outputs):
        print(f"[{stage.name}] 실패 — 선언한 산출물 누락: "
              f"{', '.join(o for o in stage.outputs if not exists(o))}")
        return "fail"

    print(f"[{stage.name}] 완료 ({took:.1f}초) → {', '.join(stage.outputs)}")

    if verify:
        for o in stage.outputs:
            old, new = before.get(o), sha256(o)
            if old is None:
                print(f"           {o}: 신규 생성")
            elif old == new:
                print(f"           {o}: 재실행 결과 동일(해시 일치)")
            else:
                print(f"           {o}: 재실행 결과 변경됨 — 입력·버전 확인 필요")
                return "changed"
    return "ok"


def main():
    ap = argparse.ArgumentParser(description="MARSWALK 데이터 파이프라인 러너")
    ap.add_argument("--check", action="store_true", help="상태만 출력")
    ap.add_argument("--dry-run", action="store_true", help="실행 계획만 출력")
    ap.add_argument("--force", action="store_true", help="최신 산출물도 다시 생성")
    ap.add_argument("--only", metavar="STAGE", help="해당 단계만 실행")
    ap.add_argument("--verify", action="store_true", help="재실행 결과를 해시로 비교")
    args = ap.parse_args()

    names = [s.name for s in STAGES]
    if args.only and args.only not in names:
        print(f"없는 단계: {args.only} (사용 가능: {', '.join(names)})")
        return 2

    print_status()
    if args.check:
        return 0

    targets = [s for s in STAGES if not args.only or s.name == args.only]
    result = {}

    for s in targets:
        mr, mn = missing_raw(s), missing_needs(s)
        if mr:
            print(f"\n[{s.name}] 건너뜀 — 원본 데이터 없음: {', '.join(mr)}")
            if s.raw_hint:
                print(f"      받는 방법: {s.raw_hint}")
            result[s.name] = "skip-raw"
            continue
        if mn:
            print(f"\n[{s.name}] 건너뜀 — 앞 단계 산출물 없음: {', '.join(mn)}")
            result[s.name] = "skip-dep"
            continue
        if not args.force and not args.verify and not stale(s):
            print(f"\n[{s.name}] 건너뜀 — 산출물이 입력보다 최신")
            result[s.name] = "skip-fresh"
            continue
        if args.dry_run:
            print(f"\n[{s.name}] 실행 예정: {s.script} {' '.join(s.args)}")
            result[s.name] = "plan"
            continue
        result[s.name] = run_stage(s, verify=args.verify)

    print("\n요약")
    print("-" * 72)
    label = {"ok": "실행 완료", "fail": "실패", "changed": "결과 변경",
             "skip-raw": "건너뜀(원본 없음)", "skip-dep": "건너뜀(입력 없음)",
             "skip-fresh": "건너뜀(최신)", "plan": "실행 예정"}
    for s in targets:
        print(f"  {s.name:<8} {label.get(result.get(s.name), '미실행')}")
    print("-" * 72)

    if any(v in ("fail", "changed") for v in result.values()):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
