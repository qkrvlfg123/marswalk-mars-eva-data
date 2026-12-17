#!/usr/bin/env python3
"""이미지 링크 점검 — 스폿 대표 사진과 POV 후보 목록이 아직 살아 있는지 확인.

Perseverance 공개 원본 이미지는 NASA 쪽 경로 변경으로 링크가 끊길 수 있습니다.
데모 팝업이 깨진 이미지를 그대로 보여주지 않도록, 배포 전에 이 스크립트로 확인합니다.

실행
----
  python scripts/check_images.py              # 스폿 4장 + POV 후보 전체
  python scripts/check_images.py --spots-only # 스폿 대표 사진만
  python scripts/check_images.py --limit 10   # POV 후보는 앞 N건만

종료 코드는 끊긴 링크 수입니다. 0 이면 전부 정상.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "marswalk-link-check"}


def head(url: str, timeout: int = 30) -> tuple[bool, str]:
    req = urllib.request.Request(url, method="HEAD", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            size = r.headers.get("Content-Length", "?")
            return r.status == 200, f"HTTP {r.status} · {size} bytes"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001 - 네트워크 예외 종류가 많습니다
        return False, f"{type(e).__name__}"


def main() -> int:
    ap = argparse.ArgumentParser(description="이미지 링크 점검")
    ap.add_argument("--spots-only", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="POV 후보 점검 건수 제한")
    args = ap.parse_args()

    broken = 0

    spots = json.loads((REPO / "data" / "spots.json").read_text(encoding="utf-8"))
    print("스폿 대표 사진")
    for s in spots:
        ok, info = head(s["img"])
        meta = s.get("img_meta") or {}
        tag = f"sol {meta.get('sol')} {meta.get('camera')} {meta.get('credit')}" if meta else "출처 메타 없음"
        print(f"  {'정상' if ok else '끊김'}  {s['name']:14s} {info:22s} {tag}")
        if not ok:
            broken += 1

    if not args.spots_only:
        pov = json.loads((REPO / "data" / "pov_candidates.json").read_text(encoding="utf-8"))
        items = pov[: args.limit] if args.limit else pov
        print(f"\nPOV 후보 {len(items)}건")
        bad = []
        for p in items:
            ok, info = head(p["img"])
            if not ok:
                bad.append((p, info))
                broken += 1
        if bad:
            for p, info in bad:
                print(f"  끊김  sol {p['sol']} {p['camera']} · {info}")
        else:
            print("  전부 정상")

    print(f"\n끊긴 링크 {broken}건")
    return broken


if __name__ == "__main__":
    raise SystemExit(main())
