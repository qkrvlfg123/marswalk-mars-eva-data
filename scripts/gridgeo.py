# -*- coding: utf-8 -*-
"""격자 기하 — 폴리곤 격자를 (행, 열) 정규 격자로 복원하고 기지 거리를 구합니다.

왜 따로 두는가
--------------
`grid.geojson` 의 `rover_m` 은 **최근접 퍼서비어런스 웨이포인트까지의 거리**다
(S5 점수용, `add_s5.py` 참조). 기지로부터의 거리가 아닙니다. 기지 칸의 `rover_m`
조차 71 m입니다. 복귀 반경 게이트는 **기지 거리**와 비교해야 하므로, 격자 좌표에서
직접 계산합니다. 두 값의 상관은 0.695 로 서로 다른 양입니다.

표준 라이브러리만 씁니다.
"""
import json
import math
import os

MARS_R = 3396190.0     # 화성 반지름 m (USGS 기준)
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


def load_lattice(path=None):
    """격자를 노드 목록·인접 색인·기지 노드·칸 크기로 바꿉니다.

    반환: (cells, idx, base_i, dx_m, dy_m)
      cells  : 칸마다 lon/lat/row/col/slope_deg/rock/rover_m/elev_m/score/comm/base_m
      idx    : {(row, col): 인덱스}
      base_i : 기지에 가장 가까운 칸의 인덱스
    """
    p = path or os.path.join(_REPO, "grid.geojson")
    key = os.path.abspath(p)
    if key in _CACHE:
        return _CACHE[key]
    with open(p, encoding="utf-8") as f:
        g = json.load(f)
    base_lon, base_lat = g["_meta"]["base"]
    cells = []
    for feat in g["features"]:
        ring = feat["geometry"]["coordinates"][0][:-1]
        pr = feat["properties"]
        cells.append({
            "lon": sum(q[0] for q in ring) / len(ring),
            "lat": sum(q[1] for q in ring) / len(ring),
            "slope_deg": float(pr.get("slope_deg") or 0.0),
            "rock": float(pr.get("rock") or 0.0),
            "rover_m": pr.get("rover_m"),      # 웨이포인트 최근접 거리 (기지 거리 아님)
            "elev_m": pr.get("elev_m"),        # DEM 평균 고도(m). 부호 있는 경사에 씀
            "score": pr.get("score"), "comm": pr.get("comm"),
        })
    lons = sorted({round(c["lon"], 6) for c in cells})
    lats = sorted({round(c["lat"], 6) for c in cells})
    ci = {v: i for i, v in enumerate(lons)}
    ri = {v: i for i, v in enumerate(lats)}
    for c in cells:
        c["col"] = ci[round(c["lon"], 6)]
        c["row"] = ri[round(c["lat"], 6)]
    lat0 = sum(lats) / len(lats)
    dx = abs((lons[1] - lons[0]) * math.pi / 180 * MARS_R * math.cos(math.radians(lat0)))
    dy = abs((lats[1] - lats[0]) * math.pi / 180 * MARS_R)
    idx = {(c["row"], c["col"]): i for i, c in enumerate(cells)}
    base_i = min(range(len(cells)),
                 key=lambda i: (cells[i]["lon"] - base_lon) ** 2
                 + (cells[i]["lat"] - base_lat) ** 2)
    b = cells[base_i]
    for c in cells:
        c["base_m"] = math.hypot((c["col"] - b["col"]) * dx, (c["row"] - b["row"]) * dy)
    out = (cells, idx, base_i, dx, dy)
    _CACHE[key] = out
    return out


def base_distances(path=None):
    """기지로부터의 직선 거리(m) 목록, 오름차순."""
    cells, _, _, _, _ = load_lattice(path)
    return sorted(c["base_m"] for c in cells)
