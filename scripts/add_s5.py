#!/usr/bin/env python3
"""S5(로버 현장 근접) 레이어를 격자에 투입하고 생명점수를 다시 계산.

지표 의미
----
`weights.json` 이 S5 를 "로버 현장 근접(in-situ 검증)", 순위 5, ROC 가중치 0.04 로
이미 정의해 두었습니다. 근거는 "직접검출은 신뢰도 최고이지만 로버가 간 곳 근처만 덮으므로
가중치는 낮게, 있으면 보너스"입니다. 이 스크립트는 그 정의를 따르며 방향을 새로 정하지 않습니다.

점수 환산
----
칸 중심에서 가장 가까운 Perseverance 웨이포인트까지의 거리로 0\\~4 를 매깁니다.
`weights.json` 의 `_score_scale`(0 없음 / 1 약한 간접 / 2 궤도 암시 / 3 강한 궤도·분광 /
4 로버 현장 확인)에 맞춰, 거리가 가까울수록 "현장 확인"에 가깝다고 봅니다.

| 최근접 거리 | S5 | 뜻 |
|---|---|---|
| ≤ 50 m | 4 | 로버가 사실상 그 칸을 지나갔다(칸 한 변 160 m) |
| ≤ 150 m | 3 | 인접 칸 수준, 같은 노두를 현장에서 관측했을 가능성 |
| ≤ 400 m | 2 | 같은 지형 단위 안 |
| ≤ 1,000 m | 1 | 약한 간접 근접 |
| > 1,000 m | 0 | 근접 근거 없음 |

0 은 "미관측"이 아니라 "근접 없음"이라는 관측 결과입니다. 트래버스 좌표가 전 구간 공개되어
있으므로 모든 칸에서 판정할 수 있고, 그래서 null 이 아니라 0 으로 넣습니다.

점수 재계산
----
`build_grid.py` 와 같은 식을 씁니다.

    score = Σ(wᵢ·Sᵢ, 투입된 i) / Σ(wᵢ, 투입된 i) / 4 × 100

S5 가 들어오면 분모의 가중치 합이 늘어나므로, 근접 근거가 없는 칸은 점수가 조금 내려가고
트래버스 근처 칸은 올라갑니다. 실행 결과로 그 변화를 출력합니다.

실행
----
  python scripts/add_s5.py --dry-run     # 변화만 계산하고 파일은 쓰지 않습니다
  python scripts/add_s5.py               # grid.geojson, grid.js 갱신
  python scripts/add_s5.py --refresh     # 웨이포인트를 다시 받습니다
"""

from __future__ import annotations

import argparse
import json
import math
import urllib.request
from pathlib import Path
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = Path(__file__).resolve().parents[1]
GRID_JSON = REPO / "grid.geojson"
GRID_JS = REPO / "grid.js"
WP_PATH = REPO / "data" / "m20_waypoints.json"
WEIGHTS = REPO / "data" / "weights.json"
WP_URL = "https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json"
MARS_R = 3396190.0  # m, USGS 기준
S5_BINS = [(50.0, 4), (150.0, 3), (400.0, 2), (1000.0, 1)]


def fetch_waypoints() -> list[dict]:
    req = urllib.request.Request(WP_URL, headers={"User-Agent": "marswalk-data-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    out = []
    for f in data.get("features", []):
        c = (f.get("geometry") or {}).get("coordinates") or []
        p = f.get("properties") or {}
        if len(c) < 2:
            continue
        out.append({"lon": float(c[0]), "lat": float(c[1]),
                    "elev_m": (float(c[2]) if len(c) > 2 else p.get("elev_geoid")),
                    "sol": p.get("sol"), "site": p.get("site"), "drive": p.get("drive"),
                    "rmc": p.get("RMC")})
    return out


def load_waypoints(refresh: bool) -> list[dict]:
    if WP_PATH.exists() and not refresh:
        payload = json.loads(WP_PATH.read_text(encoding="utf-8"))
        return payload["waypoints"]
    wps = fetch_waypoints()
    WP_PATH.write_text(json.dumps({
        "_desc": "Perseverance 트래버스 웨이포인트. S5(로버 현장 근접) 레이어 입력.",
        "_source": f"NASA MMGIS · {WP_URL}",
        "_note": "RMC(site/drive)는 로버 국지 좌표 프레임 번호. elev_m 은 지오이드 기준 고도.",
        "_count": len(wps),
        "_sol_range": [min(w["sol"] for w in wps if w["sol"] is not None),
                       max(w["sol"] for w in wps if w["sol"] is not None)],
        "waypoints": wps,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return wps


def centroid(poly: list) -> tuple[float, float]:
    ring = poly[0]
    xs = [p[0] for p in ring[:-1]] or [p[0] for p in ring]
    ys = [p[1] for p in ring[:-1]] or [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """화성 반지름 기준 평면 근사. 5 km 범위에서 오차는 무시할 수준."""
    dy = math.radians(lat2 - lat1) * MARS_R
    dx = math.radians(lon2 - lon1) * MARS_R * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(dx, dy)


def s5_from_distance(d: float) -> int:
    for limit, score in S5_BINS:
        if d <= limit:
            return score
    return 0


def recompute(props: dict, w: dict[str, float]) -> float | None:
    have = [k for k in ("S1", "S2", "S3", "S4", "S5") if props.get(k) is not None]
    wsum = sum(w.get(k, 0.0) for k in have)
    if not have or wsum <= 0:
        return None
    return round(sum(w.get(k, 0.0) * props[k] for k in have) / wsum / 4 * 100, 1)


def describe(values: list[float]) -> str:
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return "값 없음"
    mid = vals[len(vals) // 2]
    return f"최소 {vals[0]:.1f} / 중앙 {mid:.1f} / 최대 {vals[-1]:.1f} / 평균 {sum(vals)/len(vals):.1f}"


def main() -> int:
    ap = argparse.ArgumentParser(description="S5 로버 근접 레이어 투입")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh", action="store_true", help="웨이포인트 재조회")
    ap.add_argument("--zero-as-null", action="store_true",
                    help="근접 없음(>1km)을 0 대신 null 로 두어 분모에서 제외한다(비교용)")
    args = ap.parse_args()

    wps = load_waypoints(args.refresh)
    sols = [w["sol"] for w in wps if w["sol"] is not None]
    print(f"웨이포인트 {len(wps)}개 (sol {min(sols)}–{max(sols)})")

    weights = {i["key"]: i["w_roc"] for i in
               json.loads(WEIGHTS.read_text(encoding="utf-8"))["indicators"]}
    print(f"ROC 가중치: " + ", ".join(f"{k} {weights.get(k)}" for k in ("S1", "S2", "S4", "S3", "S5")))

    grid = json.loads(GRID_JSON.read_text(encoding="utf-8"))
    feats = grid["features"]
    before = [f["properties"].get("score") for f in feats]

    dist_hist = {4: 0, 3: 0, 2: 0, 1: 0, 0: 0}
    for f in feats:
        cx, cy = centroid(f["geometry"]["coordinates"])
        d = min(meters(cx, cy, w["lon"], w["lat"]) for w in wps)
        s5 = s5_from_distance(d)
        f["properties"]["S5"] = (None if (args.zero_as_null and s5 == 0) else s5)
        f["properties"]["rover_m"] = round(d, 0)
        dist_hist[s5] += 1
        f["properties"]["score"] = recompute(f["properties"], weights)

    after = [f["properties"].get("score") for f in feats]

    print("\nS5 분포 (칸 수)")
    for s in (4, 3, 2, 1, 0):
        label = {4: "≤50m 현장", 3: "≤150m", 2: "≤400m", 1: "≤1km", 0: ">1km 없음"}[s]
        print(f"  S5={s} {label:12s} {dist_hist[s]:5d}")

    print("\n생명점수 변화")
    print(f"  투입 전: {describe(before)}")
    print(f"  투입 후: {describe(after)}")
    ups = sum(1 for a, b in zip(before, after) if a is not None and b is not None and b > a)
    downs = sum(1 for a, b in zip(before, after) if a is not None and b is not None and b < a)
    print(f"  상승 {ups}칸 / 하락 {downs}칸 / 전체 {len(feats)}칸")

    print(f"  최고점: {max(v for v in before if v is not None):.1f} → "
          f"{max(v for v in after if v is not None):.1f}")

    # 20점 구간 분포와 스폿 핀 점수 (README 수치 갱신용)
    def band(vals):
        hist = {}
        for v in vals:
            if v is None:
                continue
            hist[int(v // 10) * 10] = hist.get(int(v // 10) * 10, 0) + 1
        return dict(sorted(hist.items()))
    print(f"  10점 구간 분포(투입 전): {band(before)}")
    print(f"  10점 구간 분포(투입 후): {band(after)}")

    if args.dry_run:
        print("\n--dry-run: 파일을 쓰지 않았습니다")
        return 0

    meta = grid.setdefault("_meta", {})
    meta["score_note"] = ("score=가용지표 재정규화, 현재 S1(CRISM 점토·탄산염)+S2(SIM3464 퇴적·델타)"
                          "+S5(Perseverance 트래버스 근접) 기반")
    meta["s5_note"] = ("S5=최근접 웨이포인트 거리로 환산(≤50m 4, ≤150m 3, ≤400m 2, ≤1km 1, 그 외 0). "
                       "rover_m 은 최근접 거리(m). 출처 NASA MMGIS M20 waypoints")
    meta["weights"] = {k: weights.get(k) for k in ("S1", "S2", "S4", "S3", "S5")}
    GRID_JSON.write_text(json.dumps(grid, ensure_ascii=False) + "\n", encoding="utf-8")
    GRID_JS.write_text("window.GRID = " + json.dumps(grid, ensure_ascii=False) + ";\n",
                       encoding="utf-8")
    print(f"\n저장: {GRID_JSON.name}, {GRID_JS.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
