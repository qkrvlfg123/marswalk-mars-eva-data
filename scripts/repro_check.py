"""재실행 일치 확인 - 같은 입력으로 두 번 돌려 같은 산출물이 나오는지 봅니다.

실행
    python scripts/repro_check.py                      # 원본 데이터 없이 되는 범위
    python scripts/repro_check.py --raw ../nasa         # 원본이 있는 폴더를 주면 전 단계
    python scripts/repro_check.py --raw ../nasa --write-report

왜 두 번 돌리는지
    seed 를 박는 것이 목적이 아니라 "같은 입력에 같은 결과"가 목적입니다. 격자 생성과 래스터화는
    파일을 훑는 순서와 부동소수점 누적에 영향을 받고, 사전 순회 순서나 경로가 결과에 섞이면
    재실행에서 점수가 흔들립니다. 그래서 두 번째 실행은 조건을 하나 바꿉니다 - PYTHONHASHSEED 를
    다른 값으로 두고, 코드를 복사한 임시 폴더 경로도 다르게 합니다.

비교 범위
    원본 없이  gen_biosignature.py -> data/weights.json (표준 라이브러리)
               pipeline_selftest.py 와 check_numbers.py 를 두 조건으로
    --raw 주면 calibrate_hr.py -> data/synthetic_eva.json
               make_s2.py       -> data/s2_jezero.tif
               build_grid.py    -> grid.js
    두 실행의 산출물을 바이트로 비교하고, 저장소에 커밋된 산출물과도 대조합니다.
    원본 데이터는 하드링크로 공유합니다(용량 600 MB 를 두 번 복사하지 않기 위해).

덮지 못하는 범위
    원본 공개 데이터 확보(PhysioNet, USGS SIM3464, CTX/HiRISE DEM 다운로드)는 외부 서버에
    의존하는 단계라 비교 대상이 아닙니다. 대신 원본의 sha256 을 적어 둡니다.
    DONKI 우주기상 수집(fetch_donki.py)은 NASA API 를 호출하고 호출 시점의 최신 데이터를
    받으므로 재실행 일치의 대상이 아닙니다.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
RAW_NAMES = ["physionet_data", "sim3464_extract", "jezero_dem.tif",
             "zenodo_5575824", "zenodo_4931348"]
# (산출물, 그 산출물을 만드는 run_pipeline 단계 순서, 원본이 필요한지)
PRODUCTS = [
    ("data/weights.json", ["weights"], False),
    ("data/synthetic_eva.json", ["hr"], True),
    ("data/s2_jezero.tif", ["s2"], True),
    ("grid.js", ["grid", "s5"], True),
]


def run(args, cwd, hashseed):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hashseed)
    env["PYTHONIOENCODING"] = "utf-8"
    env["MPLBACKEND"] = "Agg"
    p = subprocess.run([sys.executable, *[str(a) for a in args]], cwd=str(cwd), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def sha(path):
    h = hashlib.sha256()
    p = Path(path)
    if p.is_dir():
        for f in sorted(p.rglob("*")):
            if f.is_file():
                h.update(f.relative_to(p).as_posix().encode())
                h.update(f.read_bytes())
    else:
        with open(p, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()


def link_tree(src, dst):
    """하드링크로 복사. 같은 드라이브가 아니면 일반 복사로 넘어갑니다."""
    src, dst = Path(src), Path(dst)
    try:
        if src.is_dir():
            shutil.copytree(src, dst, copy_function=os.link)
        else:
            os.link(src, dst)
    except OSError:
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def stage(dst, raw_dir):
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "scripts", dst / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__", "repro_check.py"))
    shutil.copytree(ROOT / "data", dst / "data")      # 중간 산출물을 입력으로 쓰는 단계가 있습니다
    for name in ("grid.js", "grid.geojson"):         # 격자는 다시 만들게 합니다
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, dst / name)
    if raw_dir:
        for name in RAW_NAMES:
            src = Path(raw_dir) / name
            if not src.exists():
                return f"원본을 찾지 못함: {src}"
            link_tree(src, dst / name)
    return None


def without_data(bad, report):
    for script in ("scripts/pipeline_selftest.py", "scripts/check_numbers.py"):
        if not (ROOT / script).is_file():
            continue
        outs = []
        for hashseed in ("0", "12345"):
            d = Path(tempfile.mkdtemp(prefix="repro_nodata_"))
            try:
                rc, so, se = run([ROOT / script], d, hashseed)
                outs.append((rc, so.strip()))
            finally:
                shutil.rmtree(d, ignore_errors=True)
        if outs[0] != outs[1]:
            bad.append(f"{script} 의 판정이나 출력이 조건에 따라 달라짐")
        elif outs[0][0] != 0:
            # 두 실행이 서로 같아도 검사 자체가 실패(0 아님)했다면 통과로 적으면 안 됩니다.
            bad.append(f"{script} 가 두 조건에서 똑같이 실패함(종료 코드 {outs[0][0]}) "
                       "- 문서 수치와 커밋된 결과가 어긋난 상태다")
        else:
            report.append(f"{script} 를 두 조건(PYTHONHASHSEED 0/12345, 서로 다른 작업 폴더)으로 "
                          "돌려 종료 코드 0 와 출력 일치")


def pipeline(raw_dir, bad, report):
    targets = [(rel, names) for rel, names, needs_raw in PRODUCTS if raw_dir or not needs_raw]
    if raw_dir:
        for name in RAW_NAMES:
            p = Path(raw_dir) / name
            if p.exists():
                report.append(f"원본 `{name}` sha256 `{sha(p)}`")
    tmp = Path(tempfile.mkdtemp(prefix="repro_"))
    runs = {}
    try:
        for label, hashseed in (("A", "0"), ("B", "12345")):
            d = tmp / f"run{label}_{hashseed}"
            err = stage(d, raw_dir)
            if err:
                bad.append(err)
                return
            for rel, names in targets:
                for name in names:
                    rc, so, se = run([d / "scripts" / "run_pipeline.py", "--only", name,
                                      "--force"], d, hashseed)
                    if rc != 0:
                        bad.append(f"run{label} 단계 {name} 실패(코드 {rc}) " + (se[-1200:] or so[-1200:]))
                        return
                    print(f"    {name} 완료")
                if not (d / rel).is_file():
                    bad.append(f"run{label} 단계 {names} 가 {rel} 을 만들지 않음")
                    return
            runs[label] = {rel: sha(d / rel) for rel, _ in targets}
            print(f"  run{label} 완료 (PYTHONHASHSEED={hashseed}, 산출물 {len(runs[label])}개)")

        a, b = runs["A"], runs["B"]
        off = [k for k in sorted(a) if a[k] != b.get(k)]
        if off:
            bad.append(f"두 실행의 산출물이 다름: {off}")
        else:
            report.append(f"파이프라인 {len(targets)}단계 2회 실행 - 산출물 {len(a)}개가 바이트 "
                          f"단위로 일치: {sorted(a)}")

        cb, cr = committed_verdict(a)
        bad.extend(cb)
        report.extend(cr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", metavar="DIR", default=None,
                    help="원본 공개 데이터가 있는 폴더(physionet_data, sim3464_extract, "
                         "jezero_dem.tif 가 들어 있는 곳)")
    ap.add_argument("--write-report", action="store_true")
    ap.add_argument("--selftest", action="store_true",
                    help="이 검사 자체의 역방향 시험 - 일부러 고장 내고 미달이 뜨는지 봅니다")
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    bad, report = [], []
    print("=== 재실행 일치 확인 ===")
    v = {"python": sys.version.split()[0]}
    from importlib.metadata import version as _v
    for mod in ("numpy", "pandas", "rasterio", "pyogrio", "shapely"):
        try:
            v[mod] = _v(mod)
        except Exception:
            v[mod] = "(없음)"
    print("환경: " + " · ".join(f"{k} {x}" for k, x in v.items()))

    print("\n[대조 도구]")
    without_data(bad, report)
    print("\n[파이프라인]" + ("" if args.raw else " - 원본이 없어 weights 단계만"))
    pipeline(args.raw, bad, report)

    print("\n=== 결과 ===")
    for line in report:
        print("  " + line)
    if bad:
        print("\n=== 어긋난 항목 ===")
        for line in bad:
            print("  " + line)
        print(f"\n재실행 일치 실패 - {len(bad)}건")
    else:
        print("\n재실행 일치 확인됨")

    if args.write_report:
        from datetime import date
        out = ROOT / "docs" / "repro_report.md"
        lines = [
            "# 재실행 일치 확인 결과", "",
            f"확인 날짜 {date.today().isoformat()}. 생성 도구 `scripts/repro_check.py`.", "",
            "같은 입력으로 두 번 실행해 산출물을 바이트 단위로 비교한 기록. 두 번째 실행은 조건을 "
            "하나 바꿉니다 - `PYTHONHASHSEED` 를 다른 값으로 두고, 코드를 복사한 임시 폴더 경로도 "
            "다르게 둡니다. 원본 데이터는 하드링크로 공유합니다.", "",
            "## 환경", "", "| 항목 | 값 |", "| --- | --- |",
            *[f"| {k} | {x} |" for k, x in v.items()], "",
            "## 비교 결과", "", *[f"- {line}" for line in report], "",
        ]
        if bad:
            lines += ["## 어긋난 항목", "", *[f"- {line}" for line in bad], ""]
        lines += [
            "## 덮지 못한 범위", "",
            "- 원본 공개 데이터 확보(PhysioNet, USGS SIM3464, CTX/HiRISE DEM 다운로드)는 외부 "
            "서버에 의존하는 단계라 비교 대상이 아닙니다. 대신 원본의 sha256 을 위에 적어 뒀습니다.",
            "- `data/synthetic_eva.json` 이 커밋본과 다르게 나오면 PhysioNet 을 내려받은 "
            "범위가 다른 것. 커밋본은 992건 검사(약 57만 샘플) 전체로 보정한 값이고, 일부만 "
            "받은 환경에서는 회귀식이 달라집니다. 두 실행 사이에는 일치하므로 코드의 "
            "비결정성이 아닙니다.",
            "- DONKI 우주기상 수집(`fetch_donki.py`)은 NASA API 를 호출해 호출 시점의 최신 "
            "데이터를 받으므로 재실행 일치의 대상이 아닙니다.",
            "- 화면·이미지 확인(`check_images.py`, `check_apis.py`)은 외부 자원을 보는 검사라 "
            "여기 넣지 않았습니다.",
            "", ]
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"\n기록: {out}")

    return 1 if bad else 0




# ---------------------------------------------------------------- 이 검사의 역방향 시험

SELFTEST_CHECKER = "scripts/pipeline_selftest.py"   # without_data 가 두 조건으로 돌리는 대조 도구
SELFTEST_SELF = "scripts/repro_check.py"     # 이 파일의 저장소 안 경로


def _selftest_copy(dst):
    """git 이 추적하는 파일만 복사합니다. 데이터·가상환경·.git 은 빠집니다."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"],
                         capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        raise RuntimeError("git ls-files 실패 - 저장소 안에서 실행해야 합니다")
    for rel in [r for r in out.stdout.split(chr(0)) if r]:
        src, tgt = ROOT / rel, dst / rel
        if not src.is_file():
            continue
        tgt.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, tgt)


def committed_verdict(hashes):
    """재생성한 산출물의 해시를 커밋된 파일과 견주고 (미달, 결과) 를 돌려줍니다.

    따로 떼어 둔 이유는 역방향 시험이 원본 데이터 없이 이 판정만 돌릴 수 있게 하는 것입니다.
    파이프라인을 다시 돌리려면 공개 데이터 수 GB 가 필요해 CI 에서 할 수 없는데, 판정이
    맞는지는 해시 표만 있으면 확인됩니다.

    2026-12-07 까지 이 비교는 어긋나도 '결과' 칸에 적히기만 했습니다. 그래서 커밋된
    data/synthetic_eva.json 이 지금 코드의 결과와 어긋난 채로 종료 코드 0 이 나왔습니다
    (심박식이 HR = 70.5 + 113.2 가 아니라 88.4 + 99.9 로 바뀌어 있었습니다). 커밋된 산출물이
    지금 코드로 다시 만들어지지 않으면, 저장소를 받은 사람이 문서의 수치를 재현할 수
    없다는 뜻이므로 미달로 셉니다.
    """
    same, diff = [], []
    for rel in sorted(hashes):
        c = ROOT / rel
        if c.is_file():
            (same if sha(c) == hashes[rel] else diff).append(rel)
    bad, report = [], []
    if diff:
        bad.append(f"커밋된 산출물과 지금 코드의 결과가 다름: {diff}"
                   " - 받은 사람이 문서의 수치를 다시 만들 수 없습니다")
    if same:
        report.append(f"커밋된 산출물 {len(same)}개와 바이트 단위로 일치: {same}")
    return bad, report

def selftest():
    """일부러 고장 내고 이 검사가 미달을 내는지 봅니다.

    왜 필요한지
        재실행 일치 확인이 "통과" 라고 적는 것만 봐서는 그 판정이 실제로 작동하는지
        알 수 없습니다. 2026-12-06 에 대조 도구가 두 번 똑같이 실패해도 "종료 코드 1 과
        출력 일치" 가 통과 항목으로 적히고 전체 판정이 통과(0)로 끝나는 구멍이 있었습니다.
        실패를 두 번 똑같이 재현했다는 이유로 통과가 되는 셈이었습니다.

    대조(변조하지 않은 상태가 통과하는지)
        이 스크립트를 변조 없이 돌리는 것이 곧 대조이고, CI 가 그 실행을 이미 합니다.
        그래서 여기서는 변조한 쪽만 돌립니다. 둘을 같이 봐야 "변조를 잡습니다" 가 성립합니다.
    """
    cases = [
        ("S01 대조 도구가 0 이 아닌 코드로 끝남",
         ["raise SystemExit(3)"],
         "두 조건에서 똑같이 실패함"),
        ("S02 대조 도구의 출력이 조건에 따라 달라짐",
         ["import os as _o",
          "print('HASHSEED', _o.environ.get('PYTHONHASHSEED'))",
          "raise SystemExit(0)"],
         "조건에 따라 달라짐"),
    ]
    results = []

    # S03 은 대조 도구를 바꾸지 않습니다. 커밋본 대조 판정만 떼어 내 해시 표를 넣습니다.
    # 원본 데이터 없이 돌아가므로 CI 에서도 이 판정이 지켜집니다.
    probe = "data/synthetic_eva.json"
    real = sha(ROOT / probe)  # 지금 커밋된 파일의 해시
    bad_ok, _ = committed_verdict({probe: "0" * 64})
    bad_ctl, rep_ctl = committed_verdict({probe: real})
    said = any("커밋된 산출물과 지금 코드의 결과가 다름" in x for x in bad_ok)
    results.append(("S03 커밋된 산출물이 지금 코드의 결과와 어긋남",
                    bool(bad_ok) and said,
                    f"미달 {len(bad_ok)}건 - 해시를 틀린 값으로 넣음", False))
    results.append(("S03 의 대조: 커밋된 산출물이 맞는 경우",
                    not bad_ctl and bool(rep_ctl),
                    f"미달 {len(bad_ctl)}건 - 실제 해시를 넣음(0건이어야 합니다)", True))

    for name, inject, expect in cases:
        d = Path(tempfile.mkdtemp(prefix="repro_selftest_"))
        try:
            _selftest_copy(d)
            target = d / SELFTEST_CHECKER
            if not target.is_file():
                results.append((name, False, f"대조 도구를 찾지 못함: {SELFTEST_CHECKER}", False))
                continue
            # 대조 도구를 짧은 대체본으로 통째로 바꿉니다. 앞에 끼우는 방식은 쓰지 않습니다 -
            # 대상 파일에 from __future__ 가 있으면 "맨 앞에 와야 한다" 는 SyntaxError 가
            # 나고, 그러면 의도한 분기가 아니라 '종료 코드 0 아님' 분기로 떨어집니다
            # (marswalk/pipeline_selftest.py 20행에서 실제로 그렇게 됐습니다). 여기서 보는 것은
            # 대조 도구의 내용이 아니라 종료 코드와 출력이므로 대체본으로 충분합니다.
            target.write_text(chr(10).join(inject) + chr(10), encoding="utf-8")
            env = dict(os.environ)
            env["PYTHONHASHSEED"] = "0"
            p = subprocess.run([sys.executable, str(d / SELFTEST_SELF)], cwd=str(d), env=env,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            said = expect in (p.stdout + p.stderr)
            ok = p.returncode != 0 and said
            why = f"종료 코드 {p.returncode}"
            if not said:
                why += f', 기대 문구 "{expect}" 가 출력에 없음'
            results.append((name, ok, why, False))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    print("=== 재실행 일치 검사의 역방향 시험 ===")
    print("변조한 쪽은 미달이 떠야 하고, 대조(변조하지 않은 쪽)는 통과해야 합니다.")
    print("")
    for name, ok, why, is_control in results:
        if is_control:
            mark = "통과" if ok else "미달"
        else:
            mark = "잡아냄" if ok else "놓침"
        print(f"  [{mark}] {name} - {why}")
    n = sum(1 for _, ok, _, _ in results if ok)
    print("")
    print(f"{n} / {len(results)} 통과")
    return 0 if n == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
