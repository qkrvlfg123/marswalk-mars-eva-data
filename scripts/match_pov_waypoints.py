#!/usr/bin/env python3
"""POV 이미지에 촬영 좌표 부여 — RMC(site/drive)로 트래버스 웨이포인트와 매칭.

배경
----
Perseverance raw 이미지 API 는 위경도를 주지 않습니다. 대신 `site`/`drive` 를 주는데,
이것은 로버 국지 좌표 프레임 번호(RMC, Rover Motion Counter)입니다.
MMGIS 웨이포인트 목록(`data/m20_waypoints.json`)이 같은 RMC 를 위경도와 함께 담고 있어,
두 자료를 RMC 로 이어 붙이면 사진이 찍힌 지점의 좌표가 나옵니다.

하는 일
----
1. `data/pov_candidates.json` 각 항목의 `site`/`drive` 로 웨이포인트를 찾아
   `lon`, `lat`, `elev_m`, `rmc`, `match` 를 기록합니다
2. `data/spots.json` 의 대표 사진에 촬영 지점 좌표와 **스폿까지의 거리**를 기록합니다
   (사진이 그 지점에서 찍힌 것이 아니라는 설명을 거리 숫자로 대체합니다)

실행
----
  python scripts/match_pov_waypoints.py            # 매칭 후 두 파일 갱신
  python scripts/match_pov_waypoints.py --dry-run  # 결과만 출력
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = Path(__file__).resolve().parents[1]
POV = REPO / "data" / "pov_candidates.json"
SPOTS = REPO / "data" / "spots.json"
WP = REPO / "data" / "m20_waypoints.json"
MARS_R = 3396190.0


def meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    dy = math.radians(lat2 - lat1) * MARS_R
    dx = math.radians(lon2 - lon1) * MARS_R * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(dx, dy)


def main() -> int:
    ap = argparse.ArgumentParser(description="POV 이미지 좌표 매칭")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    wps = json.loads(WP.read_text(encoding="utf-8"))["waypoints"]
    index = {(str(w["site"]), str(w["drive"])): w for w in wps}

    pov = json.loads(POV.read_text(encoding="utf-8"))
    matched = 0
    for p in pov:
        key = (str(p.get("site")), str(p.get("drive")))
        w = index.get(key)
        if not w:
            p["match"] = "RMC 불일치"
            continue
        p["lon"], p["lat"], p["elev_m"] = w["lon"], w["lat"], w.get("elev_m")
        p["rmc"] = w.get("rmc")
        p["match"] = "RMC(site/drive) 정확 일치"
        matched += 1
    print(f"POV {len(pov)}건 중 {matched}건에 좌표 부여")

    rmcs = sorted({p.get("rmc") for p in pov if p.get("rmc")})
    print(f"  서로 다른 촬영 지점(RMC) {len(rmcs)}곳: {', '.join(rmcs)}")

    by_rmc = {}
    for p in pov:
        if p.get("rmc"):
            by_rmc.setdefault(p["rmc"], []).append(p)
    for rmc, items in sorted(by_rmc.items()):
        s = items[0]
        print(f"    {rmc}: 사진 {len(items)}장 · sol {min(i['sol'] for i in items)}"
              f"–{max(i['sol'] for i in items)} · ({s['lat']:.5f}, {s['lon']:.5f})")

    pov_by_url = {p["img"]: p for p in pov}
    spots = json.loads(SPOTS.read_text(encoding="utf-8"))
    print("\n스폿별 대표 사진 촬영 지점")
    for sp in spots:
        m = pov_by_url.get(sp["img"])
        meta = sp.setdefault("img_meta", {})
        if not m or "lat" not in m:
            meta["_note"] = "촬영 좌표 미확인"
            print(f"  {sp['name']:14s} 좌표 미확인")
            continue
        d = meters(sp["lon"], sp["lat"], m["lon"], m["lat"])
        meta.update({
            "shot_lat": m["lat"], "shot_lon": m["lon"], "shot_elev_m": m.get("elev_m"),
            "rmc": m.get("rmc"), "dist_to_spot_m": round(d, 0),
            "_note": (f"촬영 지점은 스폿에서 약 {round(d / 100) * 100:.0f} m 떨어진 로버 정차 지점"
                      f"(RMC {m.get('rmc')})입니다. 스폿 자체를 찍은 사진이 아니라 같은 지형 구역의 참고 사진. "
                      "좌표는 MMGIS 웨이포인트와 RMC 로 매칭해 얻었습니다."),
        })
        print(f"  {sp['name']:14s} RMC {m.get('rmc'):8s} 거리 {d:7.0f} m  sol {m['sol']} {m['camera']}")

    if args.dry_run:
        print("\n--dry-run: 파일을 쓰지 않았습니다")
        return 0

    POV.write_text(json.dumps(pov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SPOTS.write_text(json.dumps(spots, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n저장: data/pov_candidates.json, data/spots.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
