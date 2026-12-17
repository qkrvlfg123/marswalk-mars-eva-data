#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""격자 칸마다 DEM 평균 고도(`elev_m`)를 넣습니다.

왜
--
`grid.geojson` 의 `slope_deg` 는 칸 평균 경사의 **크기**입니다. 고도가 없으면 어느 쪽이
오르막인지 모르므로, 경로 적분(`path_integral.py`)이 왕복 양쪽에 같은 크기의 경사를
물릴 수밖에 없었습니다. 실제보다 보수적인 쪽으로 치우칩니다(`docs/15_path_integral.md`).
칸별 고도를 넣으면 구간마다 **부호 있는 경사**를 쓸 수 있고, 오르막·내리막이 갈립니다.

DEM 원본(약 86MB)은 저장소에 없습니다(`docs/6_raw_downloads.md` 로 재취득). 이 스크립트는
원본이 있을 때 한 번 돌려 `elev_m` 을 격자에 적어 두는 용도이고, 그 뒤로는 격자만 있으면
됩니다.

실행
  python scripts/add_elevation.py --dem ../nasa/jezero_dem.tif
  python scripts/add_elevation.py --dem ... --check   # 쓰지 않고 대조만
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MARS_R = 3396190.0

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass


def main() -> int:
    ap = argparse.ArgumentParser(description="격자에 DEM 평균 고도를 넣습니다")
    ap.add_argument("--dem", required=True)
    ap.add_argument("--grid", default=str(REPO / "grid.geojson"))
    ap.add_argument("--check", action="store_true", help="쓰지 않고 대조만 합니다")
    a = ap.parse_args()

    try:
        import numpy as np
        import rasterio
        from rasterio.crs import CRS
        from rasterio.warp import transform as rio_tf
    except ImportError:
        sys.exit("필요:  pip install rasterio numpy")

    g = json.loads(Path(a.grid).read_text(encoding="utf-8"))
    feats = g["features"]
    ds = rasterio.open(a.dem)
    dem = ds.read(1).astype("float64")
    if ds.nodata is not None:
        dem[dem == ds.nodata] = np.nan
    H, W = dem.shape
    src = ds.crs or CRS.from_proj4(f"+proj=longlat +R={MARS_R} +no_defs")
    GEO = CRS.from_proj4(f"+proj=longlat +R={MARS_R} +no_defs")
    inv = ~ds.transform
    print(f"DEM {W}x{H} · CRS {'위경도' if src.is_geographic else '투영'}")

    # 칸 폴리곤의 꼭짓점을 DEM 행열로 바꿔 그 사각 영역의 평균을 씁니다
    lons, lats, spans = [], [], []
    for f in feats:
        ring = f["geometry"]["coordinates"][0][:-1]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        lons += [min(xs), max(xs)]
        lats += [min(ys), max(ys)]
        spans.append(len(lons) - 2)
    px, py = rio_tf(GEO, src, lons, lats)
    cols, rows = inv * (np.asarray(px), np.asarray(py))

    n_ok = 0
    elevs = []
    for i in range(len(feats)):
        c0, c1 = sorted(cols[2 * i:2 * i + 2])
        r0, r1 = sorted(rows[2 * i:2 * i + 2])
        cc0, cc1 = int(max(0, math.floor(c0))), int(min(W, math.ceil(c1)))
        rr0, rr1 = int(max(0, math.floor(r0))), int(min(H, math.ceil(r1)))
        if cc1 <= cc0 or rr1 <= rr0:
            elevs.append(None)
            continue
        patch = dem[rr0:rr1, cc0:cc1]
        v = float(np.nanmean(patch)) if np.isfinite(patch).any() else None
        elevs.append(None if v is None else round(v, 1))
        n_ok += v is not None

    vals = [e for e in elevs if e is not None]
    print(f"칸 {len(feats):,} 중 고도 산출 {n_ok:,}개")
    print(f"고도 최소 {min(vals):,.0f} m · 중앙 {sorted(vals)[len(vals)//2]:,.0f} m · "
          f"최대 {max(vals):,.0f} m · 기복 {max(vals)-min(vals):,.0f} m")

    # 대조: 고도 차로 다시 구한 경사가 격자의 slope_deg 와 같은 쪽을 가리키는가
    ok = compare_slope(g, elevs)
    if a.check:
        return 0 if ok else 1
    if not ok:
        print("FAIL  고도에서 다시 구한 경사가 기존 slope_deg 와 맞지 않습니다. 쓰지 않습니다.")
        return 1
    for f, e in zip(feats, elevs):
        f["properties"]["elev_m"] = e
    g["_meta"]["elev_note"] = ("elev_m = CTX DEM 20m 의 칸 footprint 평균 고도(m). "
                               "경로 적분의 부호 있는 경사에 씀. scripts/add_elevation.py")
    Path(a.grid).write_text(json.dumps(g, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"기록: {a.grid}")
    return 0


def compare_slope(g, elevs) -> bool:
    """이웃 칸 고도차로 구한 경사를 격자의 slope_deg 와 대조합니다."""
    import numpy as np
    feats = g["features"]
    pts = []
    for f in feats:
        ring = f["geometry"]["coordinates"][0][:-1]
        pts.append((sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)))
    lons = sorted({round(p[0], 6) for p in pts})
    lats = sorted({round(p[1], 6) for p in pts})
    ci = {v: i for i, v in enumerate(lons)}
    ri = {v: i for i, v in enumerate(lats)}
    lat0 = sum(lats) / len(lats)
    dx = abs((lons[1] - lons[0]) * math.pi / 180 * MARS_R * math.cos(math.radians(lat0)))
    dy = abs((lats[1] - lats[0]) * math.pi / 180 * MARS_R)
    idx = {}
    for k, (lo, la) in enumerate(pts):
        idx[(ri[round(la, 6)], ci[round(lo, 6)])] = k

    got, want = [], []
    for (r, c), k in idx.items():
        e = elevs[k]
        if e is None:
            continue
        ns = {}
        for name, (dr, dc), step in (("x", (0, 1), dx), ("y", (1, 0), dy)):
            a_, b_ = idx.get((r - dr, c - dc)), idx.get((r + dr, c + dc))
            if a_ is None or b_ is None or elevs[a_] is None or elevs[b_] is None:
                break
            ns[name] = (elevs[b_] - elevs[a_]) / (2 * step)
        else:
            s = math.degrees(math.atan(math.hypot(ns["x"], ns["y"])))
            got.append(s)
            want.append(feats[k]["properties"]["slope_deg"])
    if len(got) < 100:
        print("대조할 칸이 모자람")
        return False
    got, want = np.array(got), np.array(want)
    r = float(np.corrcoef(got, want)[0, 1])
    print(f"대조 {len(got):,}칸 — 고도차 경사 대 격자 slope_deg: 상관 {r:.3f}, "
          f"중앙값 {np.median(got):.2f}° 대 {np.median(want):.2f}°")
    if r < 0.7:
        print("  상관이 낮습니다. 좌표 대응이 어긋났을 수 있습니다")
        return False
    print("  같은 지형을 가리킵니다 (160m 칸 평균과 중앙차분이라 값은 완전히 같지 않습니다)")
    return True


if __name__ == "__main__":
    raise SystemExit(main())
