#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 가 돌리는 검증들이 표준 라이브러리만으로 도는지 확인.

CI 는 의존성을 설치하지 않습니다. numpy·pandas 가 필요한 스크립트를 CI 단계에 넣으면
`ModuleNotFoundError` 로 죽습니다. 실제로 그렇게 한 번 깨졌다
(`docs/15_path_integral.md`). 그래서 그 조건을 검사로 남깁니다.

방법은 두 가지를 겹칩니다.
1. **임포트 차단** — `numpy`·`pandas`·`scipy` 자리에 바로 ImportError 를 내는 모듈을
   놓고 `PYTHONPATH` 앞에 둡니다. 전이 의존까지 걸립니다.
2. **워크플로 대조** — `.github/workflows/tests.yml` 의 `run:` 명령을 읽어, 거기 적힌
   것과 같은 목록을 검사합니다. 단계가 늘어나면 이 검사도 따라 늘어납니다.

실행
  python scripts/check_stdlib_only.py
  python scripts/check_stdlib_only.py --reverse   # 반대 방향 시험
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(REPO, ".github", "workflows", "tests.yml")
BLOCKED = ("numpy", "pandas", "scipy", "matplotlib", "rasterio", "geopandas")


SELF = os.path.basename(os.path.abspath(__file__))


def workflow_commands() -> list[list[str]]:
    """워크플로의 `run: python scripts/...` · `tests/...` 명령 목록. 자기 자신은 뺍니다.

    이 스크립트도 워크플로 단계이므로 빼지 않으면 자기를 다시 불러 재귀합니다.
    """
    with open(WORKFLOW, encoding="utf-8") as fh:
        text = fh.read()
    out = []
    for m in re.finditer(r"run:\s*python\s+((?:scripts|tests)/\S+(?:\s+--\S+)*)", text):
        cmd = m.group(1).split()
        if os.path.basename(cmd[0]) == SELF:
            continue
        out.append(cmd)
    return out


def make_blocker(tmp: str) -> str:
    """임포트하면 바로 실패하는 가짜 모듈들을 둔 폴더."""
    d = os.path.join(tmp, "blocker")
    os.makedirs(d, exist_ok=True)
    for mod in BLOCKED:
        with open(os.path.join(d, mod + ".py"), "w", encoding="ascii") as fh:
            fh.write(f"raise ImportError({mod!r} + ' blocked: CI installs no dependencies')\n")
    return d


def run_blocked(cmd: list[str], blocker: str):
    env = dict(os.environ)
    env["PYTHONPATH"] = blocker + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable] + cmd, cwd=REPO, env=env,
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def check(reverse: bool) -> int:
    cmds = workflow_commands()
    if not cmds:
        print("FAIL  워크플로에서 `run: python scripts/...` 단계를 찾지 못함")
        return 1

    tmp = tempfile.mkdtemp(prefix="stdlib_check_")
    try:
        blocker = make_blocker(tmp)

        if reverse:
            # 반대 방향 시험 — numpy 를 쓰는 스크립트를 넣으면 잡아내야 합니다
            probe = os.path.join(REPO, "scripts", "_stdlib_probe_tmp.py")
            with open(probe, "w", encoding="utf-8") as fh:
                fh.write("import numpy\nprint('numpy loaded')\n")
            try:
                r = run_blocked(["scripts/_stdlib_probe_tmp.py"], blocker)
                caught = r.returncode != 0 and "blocked" in (r.stderr or "")
                print("반대 방향 시험 — numpy 를 쓰는 스크립트를 넣으면 "
                      f"{'잡아낸다' if caught else '못 잡는다'} → "
                      f"{'PASS' if caught else 'FAIL'}")
                return 0 if caught else 1
            finally:
                if os.path.exists(probe):
                    os.remove(probe)

        print(f"워크플로 단계 {len(cmds)}개를 numpy·pandas·scipy 없이 실행\n")
        bad = []
        for cmd in cmds:
            r = run_blocked(cmd, blocker)
            name = " ".join(cmd).replace("scripts/", "")
            lines = [l for l in (r.stdout or "").strip().splitlines() if l.strip()]
            tail = lines[-1][:52] if lines else ""
            if r.returncode == 0:
                print(f"OK    {name:<42} {tail}")
                continue
            err = [l for l in (r.stderr or "").splitlines() if "Error" in l]
            print(f"FAIL  {name:<42} {(err[-1] if err else tail)[:52]}")
            bad.append((name, err[-1] if err else "종료코드 %d" % r.returncode))

        print()
        if bad:
            for name, why in bad:
                print(f"FAIL  {name} — {why}")
            print()
            print("CI 는 의존성을 설치하지 않습니다. 위 단계는 표준 라이브러리만 쓰도록 "
                  "고치거나, 워크플로에서 빼야 합니다.")
            return 1
        print(f"워크플로 {len(cmds)}단계 전부 표준 라이브러리만으로 통과")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="CI 단계의 표준 라이브러리 의존 확인")
    ap.add_argument("--reverse", action="store_true", help="반대 방향 시험")
    raise SystemExit(check(ap.parse_args().reverse))
