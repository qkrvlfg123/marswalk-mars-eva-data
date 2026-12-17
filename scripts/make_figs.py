#!/usr/bin/env python3
"""저장소 데이터로 README 그림을 다시 만듭니다. SVG, 표준 라이브러리만.

입력은 모두 저장소 안의 파일입니다 (`grid.geojson`, `data/*.json`) 과 `scripts/` 의
모델 함수. 외부 자료나 네트워크를 쓰지 않으므로 같은 커밋에서 몇 번 돌려도 같은
바이트가 나옵니다. 그 일치는 `scripts/check_figs.py` 가 확인합니다.

실행
----
  python scripts/make_figs.py            # docs/figs/*.svg 를 다시 씁니다
  python scripts/make_figs.py --check    # 다시 만든 결과가 커밋본과 같은지만 봅니다

그림
----
  fig1_score_grid      생명점수 격자 3,067칸과 데모 핀
  fig2_safety_layers   안전 레이어 세 장 — 교신 음영 · 경사 · 암석 피복
  fig3_biochain        생체 모델 체인 (경사 → 대사율 → 산소 → 복귀 반경)
  fig4_eva_timeline    합성 EVA 시계열 (심박 · %VO2 · 산소)
  fig5_hr_regression   심박 회귀식과 시나리오 점
  fig6_reach_compare   평지 가정 대 경로 적분 도달 칸
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

FIGS = ROOT / "docs" / "figs"

INK = "#1b2430"
MUTED = "#5b6b7b"
LINE = "#c6d0da"
BG = "#ffffff"
PANEL = "#f7f9fb"

SCORE_BINS = [(30, "#e8eef4"), (40, "#bcd4e6"), (60, "#7fb0d4"),
              (80, "#3f7fb5"), (101, "#11486f")]
SCORE_LABELS = ["21.6–30", "30–40", "40–60", "60–80", "80–100"]


# ───────────────────────────── 공통 ─────────────────────────────
def fmt(v: float) -> str:
    """좌표 문자열. 소수 한 자리로 고정해 재실행 결과가 흔들리지 않게 합니다."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def esc(t: str) -> str:
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def text(x, y, t, size=13, fill=INK, anchor="start", weight="normal"):
    return (f'<text x="{fmt(x)}" y="{fmt(y)}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" '
            f'font-family="Pretendard, \'Malgun Gothic\', sans-serif">{esc(t)}</text>')


def rect(x, y, w, h, fill="none", stroke="none", rx=0, sw=1, op=None):
    o = f' opacity="{op}"' if op is not None else ""
    return (f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" rx="{rx}"{o}/>')


def line(x1, y1, x2, y2, stroke=LINE, sw=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{fmt(x1)}" y1="{fmt(y1)}" x2="{fmt(x2)}" y2="{fmt(y2)}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>')


def circle(cx, cy, r, fill="none", stroke="none", sw=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>')


def svg(width, height, body, title):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">\n'
            f'<title>{esc(title)}</title>\n'
            f'{rect(0, 0, width, height, fill=BG)}\n')
    return head + "\n".join(body) + "\n</svg>\n"


def write(name: str, content: str, out: dict):
    out[name] = content


# ───────────────────────────── 데이터 ─────────────────────────────
def load_grid():
    with open(ROOT / "grid.geojson", encoding="utf-8") as fh:
        g = json.load(fh)
    cells = []
    for ft in g["features"]:
        ring = ft["geometry"]["coordinates"][0]
        lons = [p[0] for p in ring]
        lats = [p[1] for p in ring]
        p = dict(ft["properties"])
        p["lon0"], p["lon1"] = min(lons), max(lons)
        p["lat0"], p["lat1"] = min(lats), max(lats)
        cells.append(p)
    return g["_meta"], cells


def load_json(rel):
    with open(ROOT / rel, encoding="utf-8") as fh:
        return json.load(fh)


class Proj:
    """등거리 원통 도법. 경도는 기지 위도의 cos 으로 줄입니다."""

    def __init__(self, cells, x0, y0, w, h):
        lat0 = sum(c["lat0"] + c["lat1"] for c in cells) / (2 * len(cells))
        self.k = math.cos(math.radians(lat0))
        xs = [c["lon0"] * self.k for c in cells] + [c["lon1"] * self.k for c in cells]
        ys = [c["lat0"] for c in cells] + [c["lat1"] for c in cells]
        self.xmin, self.xmax = min(xs), max(xs)
        self.ymin, self.ymax = min(ys), max(ys)
        sx = w / (self.xmax - self.xmin)
        sy = h / (self.ymax - self.ymin)
        self.s = min(sx, sy)
        self.x0 = x0 + (w - (self.xmax - self.xmin) * self.s) / 2
        self.y0 = y0 + (h - (self.ymax - self.ymin) * self.s) / 2

    def x(self, lon):
        return self.x0 + (lon * self.k - self.xmin) * self.s

    def y(self, lat):
        return self.y0 + (self.ymax - lat) * self.s

    def m_to_px(self, m):
        """자오선 1도 = 59,000 m (화성 반지름 3,389.5 km) 기준 환산."""
        deg = m / (math.pi * 3389500.0 / 180.0)
        return deg * self.s


def cell_paths(cells, proj, color_of):
    """같은 색 칸을 한 path 로 묶는다 — 칸마다 rect 를 쓰면 파일이 다섯 배가 됩니다."""
    buckets: dict[str, list[str]] = {}
    for c in cells:
        col = color_of(c)
        if col is None:
            continue
        x1, x2 = proj.x(c["lon0"]), proj.x(c["lon1"])
        y1, y2 = proj.y(c["lat1"]), proj.y(c["lat0"])
        w, h = x2 - x1, y2 - y1
        buckets.setdefault(col, []).append(
            f"M{fmt(x1)} {fmt(y1)}h{fmt(w)}v{fmt(h)}h{fmt(-w)}z")
    return [f'<path d="{"".join(v)}" fill="{k}"/>' for k, v in sorted(buckets.items())]


def score_color(v):
    for hi, col in SCORE_BINS:
        if v < hi:
            return col
    return SCORE_BINS[-1][1]


def legend(x, y, items, title=None, swatch=12, gap=18):
    out = []
    if title:
        out.append(text(x, y, title, size=12, fill=MUTED, weight="bold"))
        y += 16
    for col, lab in items:
        out.append(rect(x, y - swatch + 2, swatch, swatch, fill=col, stroke="#ffffff", sw=0.5))
        out.append(text(x + swatch + 6, y, lab, size=12, fill=INK))
        y += gap
    return out, y


def footer(x, y, src, cmd):
    return [text(x, y, f"출처 {src}", size=11, fill=MUTED),
            text(x, y + 15, f"생성 python scripts/make_figs.py — {cmd}", size=11, fill=MUTED)]


def nearest_cell(cells, lon, lat):
    """핀 좌표에 가장 가까운 칸. 핀의 점수는 파일 추정값이 아니라 이 칸의 score입니다."""
    k = math.cos(math.radians(lat))
    best, bd = None, None
    for c in cells:
        clon = (c["lon0"] + c["lon1"]) / 2
        clat = (c["lat0"] + c["lat1"]) / 2
        d = ((clon - lon) * k) ** 2 + (clat - lat) ** 2
        if bd is None or d < bd:
            best, bd = c, d
    return best


def hr_coeffs():
    """심박 회귀 계수를 data/crew_spec.json 의 식 문자열에서 뽑습니다."""
    spec = load_json("data/crew_spec.json")
    f = spec["hr_model"]["formula"]
    m = re.search(r"HR\s*=\s*([\d.]+)\s*\+\s*([\d.]+)\s*\*", f)
    if not m:
        raise ValueError(f"심박식을 읽지 못함: {f}")
    return (float(m.group(1)), float(m.group(2)),
            float(spec["hr_model"]["r2"]), float(spec["hrmax"]["value"]))


# ───────────────────────── 그림 1 생명점수 격자 ─────────────────────────
def fig_score_grid(meta, cells, out):
    W, H = 940, 640
    b = []
    b.append(text(40, 44, "생명점수 격자 — 기지 5 km 안 3,067칸", size=20, weight="bold"))
    b.append(text(40, 66, "칸 약 160 m · 점수는 투입된 지표만 재정규화한 0–100 값",
                 size=13, fill=MUTED))
    proj = Proj(cells, 40, 86, 560, 500)
    b.append(rect(40, 86, 560, 500, fill=PANEL))
    b += cell_paths(cells, proj, lambda c: score_color(c["score"]))

    bx, by = proj.x(meta["base"][0]), proj.y(meta["base"][1])
    b.append(circle(bx, by, proj.m_to_px(5000), stroke="#2f4858", sw=1.2, dash="5 4"))
    b.append(circle(bx, by, 5, fill="#ffffff", stroke=INK, sw=2))
    b.append(text(bx + 10, by + 4, "기지", size=12, weight="bold"))

    spots = load_json("data/spots.json")
    for i, s in enumerate(spots):
        sx, sy = proj.x(s["lon"]), proj.y(s["lat"])
        b.append(circle(sx, sy, 6, fill="#e4572e", stroke="#ffffff", sw=1.6))
        b.append(text(sx, sy - 11, str(i + 1), size=11, anchor="middle",
                      weight="bold", fill="#8c2f14"))

    counts = []
    lo = 0.0
    for (hi, col), lab in zip(SCORE_BINS, SCORE_LABELS):
        n = sum(1 for c in cells if lo <= c["score"] < hi)
        counts.append((col, f"{lab}점 · {n:,}칸"))
        lo = hi
    items, y = legend(630, 110, counts, "생명점수 구간")
    y += 6
    b.append(text(630, y, "데모 핀 4개 — 최근접 칸의 점수", size=12, fill=MUTED, weight="bold"))
    y += 18
    for i, s in enumerate(spots):
        b.append(circle(636, y - 4, 5, fill="#e4572e", stroke="#ffffff", sw=1.4))
        cell = nearest_cell(cells, s["lon"], s["lat"])
        b.append(text(648, y, f"{i + 1}. {s['name']} · {cell['score']:.1f}점", size=12))
        y += 18
    b += items
    sc = [c["score"] for c in cells]
    y += 10
    b.append(text(630, y, f"최소 {min(sc):.1f} · 평균 {sum(sc) / len(sc):.1f} · "
                          f"최대 {max(sc):.0f}", size=12, fill=INK))
    b += footer(40, 606, "CRISM 광물맵(S1) · USGS SIM 3464 지질맵(S2) · "
                         "Perseverance 트래버스(S5) · grid.geojson",
                "fig1_score_grid")
    write("fig1_score_grid.svg", svg(W, H, b, "생명점수 격자"), out)


# ───────────────────────── 그림 2 안전 레이어 ─────────────────────────
def fig_safety_layers(meta, cells, out):
    W, H = 980, 500
    b = []
    b.append(text(40, 42, "안전 레이어 — 점수가 아니라 통행과 교신을 가르는 세 겹",
                 size=20, weight="bold"))
    b.append(text(40, 64, "같은 격자 위에 따로 얹습니다. 생명점수에는 들어가지 않습니다.",
                 size=13, fill=MUTED))

    n_shadow = sum(1 for c in cells if c["comm"] == "shadow")
    n_block = sum(1 for c in cells if c["slope_deg"] >= 13.0)  # 기본 프로필 유산소 한계
    max_slope = max(c["slope_deg"] for c in cells)
    max_rock = max(c["rock"] for c in cells)

    panels = [
        ("교신 음영", f"지형에 가려 시선이 끊긴 칸 {n_shadow:,}",
         lambda c: "#b3261e" if c["comm"] == "shadow" else "#dde5ec",
         [("#b3261e", f"shadow {n_shadow:,}칸"),
          ("#dde5ec", f"clear {len(cells) - n_shadow:,}칸")]),
        ("경사", f"통행 차단은 25° 초과 · 격자 최대 {max_slope:.1f}° 라 차단 칸 0",
         lambda c: ("#7f2704" if c["slope_deg"] >= 13 else
                    "#e36414" if c["slope_deg"] >= 9 else
                    "#f6b26b" if c["slope_deg"] >= 5 else "#fdf0df"),
         [("#7f2704", f"13° 이상 {n_block}칸 (유산소 한계 초과)"), ("#e36414", "9–13°"),
          ("#f6b26b", "5–9°"), ("#fdf0df", "5° 미만")]),
        ("암석 피복", f"간선비용 ×(1+2·rock) · 최대 {max_rock:.2f}",
         lambda c: ("#3c2f6b" if c["rock"] >= 0.24 else
                    "#6c5ce7" if c["rock"] >= 0.16 else
                    "#a79bf0" if c["rock"] >= 0.08 else "#eceaf9"),
         [("#3c2f6b", "0.24 이상"), ("#6c5ce7", "0.16–0.24"),
          ("#a79bf0", "0.08–0.16"), ("#eceaf9", "0.08 미만")]),
    ]

    for i, (name, sub, color_of, keys) in enumerate(panels):
        px = 40 + i * 310
        b.append(text(px, 94, name, size=15, weight="bold"))
        b.append(text(px, 112, sub, size=12, fill=MUTED))
        b.append(rect(px, 122, 280, 240, fill=PANEL))
        proj = Proj(cells, px, 122, 280, 240)
        b += cell_paths(cells, proj, color_of)
        bx, by = proj.x(meta["base"][0]), proj.y(meta["base"][1])
        b.append(circle(bx, by, 3.5, fill="#ffffff", stroke=INK, sw=1.5))
        items, _ = legend(px, 388, keys)
        b += items

    b += footer(40, 470, "DEM 시선 판정(교신) · CTX DEM 20 m(경사) · "
                         "THEMIS 열관성 Zenodo 4931348(암석)", "fig2_safety_layers")
    write("fig2_safety_layers.svg", svg(W, H, b, "안전 레이어"), out)


# ───────────────────────── 그림 3 생체 모델 체인 ─────────────────────────
def fig_biochain(out):
    import biomodel
    prof = biomodel.build_profile()
    a, bc, _r2, _cap = hr_coeffs()
    rows = []
    for slope in (0.0, 5.0, 10.0, 13.0):
        m = biomodel.step_metrics(prof, 20.0, 1.0, slope, hr_intercept=a, hr_slope=bc)
        rows.append((slope, m["metabolic_W"], m["o2_L_min"], m["pctVO2"],
                     m["hr_bpm"], m["sustainable"]))

    import sortie_radius
    r_default = sortie_radius.radius_m(prof, 20.0, 1.0, 180.0)[0]
    r_zero = sortie_radius.radius_m(prof, 20.0, 1.0, 0.0)[0]

    W, H = 980, 520
    b = [text(40, 42, "생체 모델 체인 — 경사 한 칸이 목적지를 잠그는 경로",
              size=20, weight="bold"),
         text(40, 64, "앞 단계의 출력이 다음 단계의 입력. 어느 상수를 바꾸든 반경까지 내려갑니다.",
              size=13, fill=MUTED)]

    steps = [("경사", "slope_deg", "격자 칸의 DEM 경사", "#2f4858"),
             ("대사율", "Pandolf", "W = f(체중, 하중, 속도, 경사)", "#1f6f8b"),
             ("산소 소모", "VO₂", "L/min = W ÷ 20.9 kJ/L", "#2e8b74"),
             ("심박·지속성", "HR, %VO₂", "HR = 절편 + 기울기·%VO₂", "#b07d2b"),
             ("복귀 반경", "m, 칸", "소모품 예비분 20% 남기는 거리", "#8c3b3b")]
    bw, bh, gap = 150, 86, 36
    for i, (name, tag, sub, col) in enumerate(steps):
        x = 40 + i * (bw + gap)
        b.append(rect(x, 96, bw, bh, fill="#ffffff", stroke=col, sw=1.6, rx=8))
        b.append(text(x + 12, 122, name, size=14, weight="bold", fill=col))
        b.append(text(x + 12, 142, tag, size=12, fill=INK))
        b.append(text(x + 12, 162, sub, size=10.5, fill=MUTED))
        if i < len(steps) - 1:
            ax = x + bw
            b.append(line(ax + 6, 139, ax + gap - 10, 139, stroke=MUTED, sw=1.4))
            b.append(f'<path d="M{fmt(ax + gap - 10)} 139l-7 -4v8z" fill="{MUTED}"/>')

    b.append(text(40, 216, "기본 프로필(80 kg · 34세 · VO₂peak 37.5 · 하중 20 kg · 1.0 m/s)에서 "
                           "경사만 바꾼 값", size=13, weight="bold"))
    cols = [("경사", 40, 70), ("대사율 W", 150, 110), ("산소 L/min", 300, 110),
            ("%VO₂", 450, 90), ("심박 bpm", 580, 100), ("지속 가능", 710, 110)]
    y = 244
    b.append(line(40, y + 8, 860, y + 8, stroke=LINE))
    for lab, x, _ in cols:
        b.append(text(x, y, lab, size=12, fill=MUTED, weight="bold"))
    for j, (slope, w, o2, pct, hr, ok) in enumerate(rows):
        yy = y + 32 + j * 28
        vals = [f"{slope:.0f}°", f"{w:,.0f}", f"{o2:.2f}", f"{pct:.2f}",
                f"{hr:.0f}", "가능" if ok else "불가"]
        for (lab, x, _), v in zip(cols, vals):
            fill = "#b3261e" if (lab == "지속 가능" and not ok) else INK
            b.append(text(x, yy, v, size=13, fill=fill))
        b.append(line(40, yy + 8, 860, yy + 8, stroke="#eef2f6"))

    b.append(rect(40, 396, 820, 56, fill=PANEL, rx=8))
    b.append(text(56, 420, f"복귀 반경 — 목적지 작업 0분이면 {r_zero:,.0f} m, "
                           f"180분이면 {r_default:,.0f} m", size=13, weight="bold"))
    b.append(text(56, 440, "작업 시간은 소모품을 먼저 먹으므로, 같은 체력에서도 갈 수 있는 "
                           "거리가 줄어듭니다.", size=12, fill=MUTED))
    b += footer(40, 482, "Pandolf 1977 대사율식 · PhysioNet 심박 회귀 "
                         "(DOI 10.13026/7ezk-j442) · 아폴로 15–17 PLSS 소모품",
                "fig3_biochain")
    write("fig3_biochain.svg", svg(W, H, b, "생체 모델 체인"), out)


# ───────────────────────── 그림 4 합성 EVA 시계열 ─────────────────────────
def fig_eva_timeline(out):
    eva = load_json("data/synthetic_eva.json")
    sc = eva["scenario"]
    W, H = 940, 520
    px0, py0, pw, ph = 70, 110, 700, 250
    b = [text(40, 42, "합성 EVA 시계열 — 경사와 하중이 심박·지속성으로 나타나는 모습",
              size=20, weight="bold"),
         text(40, 64, "커밋된 data/synthetic_eva.json 의 6스텝. 모델 출력이며 실제 대원 측정이 아닙니다.",
              size=13, fill=MUTED)]
    b.append(rect(px0, py0, pw, ph, fill=PANEL))

    hr_lo, hr_hi = 100, 200
    ts = [s["t_min"] for s in sc]
    tmin, tmax = min(ts), max(ts)

    def X(t):
        return px0 + (t - tmin) / (tmax - tmin) * pw

    def Yhr(v):
        return py0 + ph - (v - hr_lo) / (hr_hi - hr_lo) * ph

    for v in range(hr_lo, hr_hi + 1, 20):
        b.append(line(px0, Yhr(v), px0 + pw, Yhr(v), stroke="#e4eaf0"))
        b.append(text(px0 - 10, Yhr(v) + 4, str(v), size=11, fill=MUTED, anchor="end"))
    b.append(text(px0 - 10, py0 - 12, "심박 bpm", size=12, fill=MUTED, anchor="start"))

    cap = eva["_profile"]["hrmax_bpm"]
    b.append(line(px0, Yhr(cap), px0 + pw, Yhr(cap), stroke="#b3261e", sw=1.2, dash="6 4"))
    b.append(text(px0 + pw - 4, Yhr(cap) - 8, f"HRmax {cap} bpm", size=11,
                  fill="#b3261e", anchor="end"))

    pts = " ".join(f"{fmt(X(s['t_min']))},{fmt(Yhr(s['HR_bpm']))}" for s in sc)
    b.append(f'<polyline points="{pts}" fill="none" stroke="#1f6f8b" stroke-width="2.4"/>')
    for s in sc:
        x, y = X(s["t_min"]), Yhr(s["HR_bpm"])
        col = "#1f6f8b" if s["sustainable"] else "#b3261e"
        b.append(circle(x, y, 5, fill=col, stroke="#ffffff", sw=1.6))
        b.append(text(x, y - 12, f"{s['HR_bpm']}", size=11, anchor="middle", fill=col))
        b.append(text(x, py0 + ph + 20, f"{s['t_min']}분", size=11, anchor="middle", fill=MUTED))
        b.append(text(x, py0 + ph + 38, f"{s['slope_deg']:.0f}° / {s['load_kg']:.0f}kg",
                      size=11, anchor="middle", fill=INK))
        b.append(text(x, py0 + ph + 56, f"%VO₂ = {s['pctVO2']:.2f}", size=11,
                      anchor="middle", fill=MUTED))
        b.append(text(x, py0 + ph + 74, "지속 가능" if s["sustainable"] else "한계 초과",
                      size=11, anchor="middle", fill=col, weight="bold"))

    items, _ = legend(790, 130, [("#1f6f8b", "지속 가능"), ("#b3261e", "한계 초과 (%VO₂ > 1.0)")],
                      "스텝 판정")
    b += items
    b.append(text(790, 196, "경사 15°·하중 25 kg 에서", size=11, fill=MUTED))
    b.append(text(790, 212, "%VO₂ 가 1 을 넘어 멈춥니다.", size=11, fill=MUTED))
    b += footer(40, 496, "data/synthetic_eva.json (PhysioNet 심박 회귀 + Pandolf 대사율)",
                "fig4_eva_timeline")
    write("fig4_eva_timeline.svg", svg(W, H, b, "합성 EVA 시계열"), out)


# ───────────────────────── 그림 5 심박 회귀 ─────────────────────────
def fig_hr_regression(out):
    eva = load_json("data/synthetic_eva.json")
    a, bcoef, r2, cap = hr_coeffs()

    W, H = 860, 470
    px0, py0, pw, ph = 80, 100, 580, 280
    b = [text(40, 42, "심박 회귀 — %VO₂ 하나로 심박을 환산", size=20, weight="bold"),
         text(40, 64, f"PhysioNet 트레드밀 검사 981건(567,793샘플) 보정. "
                      f"HR = {a:g} + {bcoef:g}·%VO₂, R² = {r2:g}", size=13, fill=MUTED)]
    b.append(rect(px0, py0, pw, ph, fill=PANEL))

    xlo, xhi, ylo, yhi = 0.0, 1.3, 60, 200

    def X(v):
        return px0 + (v - xlo) / (xhi - xlo) * pw

    def Y(v):
        return py0 + ph - (v - ylo) / (yhi - ylo) * ph

    for v in range(ylo, yhi + 1, 20):
        b.append(line(px0, Y(v), px0 + pw, Y(v), stroke="#e4eaf0"))
        b.append(text(px0 - 10, Y(v) + 4, str(v), size=11, fill=MUTED, anchor="end"))
    for v in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2):
        b.append(line(X(v), py0, X(v), py0 + ph, stroke="#eef2f6"))
        b.append(text(X(v), py0 + ph + 18, f"{v:.1f}", size=11, fill=MUTED, anchor="middle"))
    b.append(text(px0, py0 - 12, "심박 bpm", size=12, fill=MUTED))
    b.append(text(px0 + pw, py0 + ph + 40, "%VO₂ (VO₂peak 대비)", size=12,
                  fill=MUTED, anchor="end"))

    seg = []
    for i in range(0, 131):
        x = i / 100.0
        seg.append((X(x), Y(min(a + bcoef * x, cap))))
    b.append('<polyline points="' + " ".join(f"{fmt(x)},{fmt(y)}" for x, y in seg) +
             '" fill="none" stroke="#1f6f8b" stroke-width="2.4"/>')
    b.append(line(px0, Y(cap), px0 + pw, Y(cap), stroke="#b3261e", sw=1.2, dash="6 4"))
    b.append(text(px0 + 8, Y(cap) - 8, f"HRmax 상한 {cap:g} bpm (220 − 나이)", size=11,
                  fill="#b3261e"))
    b.append(line(X(1.0), py0, X(1.0), py0 + ph, stroke="#8c6d1f", sw=1.2, dash="4 4"))
    b.append(text(X(1.0) + 6, py0 + 18, "%VO₂ = 1.0 — 지속 한계", size=11, fill="#8c6d1f"))

    for s in eva["scenario"]:
        x, y = X(s["pctVO2"]), Y(s["HR_bpm"])
        col = "#1f6f8b" if s["sustainable"] else "#b3261e"
        b.append(circle(x, y, 5.5, fill=col, stroke="#ffffff", sw=1.6))
    items, _ = legend(680, 130,
                      [("#1f6f8b", "시나리오 스텝 (지속 가능)"),
                       ("#b3261e", "시나리오 스텝 (한계 초과)")], "올린 점")
    b += items
    b.append(text(680, 212, "회귀선이 상한에서 꺾이는", size=11, fill=MUTED))
    b.append(text(680, 228, "지점부터는 심박으로", size=11, fill=MUTED))
    b.append(text(680, 244, "부하를 더 구분하지 못합니다.", size=11, fill=MUTED))
    b += footer(40, 448, "PhysioNet Treadmill Maximal Exercise Tests "
                         "(DOI 10.13026/7ezk-j442) · data/crew_spec.json", "fig5_hr_regression")
    write("fig5_hr_regression.svg", svg(W, H, b, "심박 회귀"), out)


# ───────────────────────── 그림 6 도달 범위 ─────────────────────────
def fig_reach_compare(meta, cells, out):
    import biomodel
    import sortie_radius
    import path_integral
    import gridgeo

    prof = biomodel.build_profile()
    load, speed, station = 20.0, 1.0, 180.0

    lat_cells = gridgeo.load_lattice()[0]
    r_flat = sortie_radius.radius_m(prof, load, speed, station)[0]
    flat_ok = []
    for c in lat_cells:
        m = biomodel.step_metrics(prof, load, speed, c["slope_deg"])
        flat_ok.append(m["sustainable"] and c["base_m"] <= r_flat)

    r = path_integral.run(prof, load, speed, station)
    pi_ok = [False] * len(lat_cells)
    for i, _a, _u in r["ok_list"]:
        pi_ok[i] = True

    W, H = 980, 560
    b = [text(40, 42, "도달 가능 칸 — 평지 가정과 경로 적분", size=20, weight="bold"),
         text(40, 64, "같은 프로필·같은 조건에서 거리 정의만 바꾼 결과. "
                      "하중 20 kg · 1.0 m/s · 목적지 작업 180분.", size=13, fill=MUTED)]

    n_flat = sum(flat_ok)
    n_pi = sum(pi_ok)
    panels = [("평지 가정", f"직선 거리 ≤ 반경 {r_flat:,.0f} m · 도달 {n_flat:,}칸",
               flat_ok, "#2e8b74"),
              ("경로 적분", f"경사·암석을 물린 최소비용 경로 · 도달 {n_pi:,}칸",
               pi_ok, "#1f6f8b")]
    for i, (name, sub, flags, col) in enumerate(panels):
        px = 40 + i * 330
        b.append(text(px, 100, name, size=15, weight="bold"))
        b.append(text(px, 118, sub, size=12, fill=MUTED))
        b.append(rect(px, 130, 300, 280, fill=PANEL))
        proj = Proj(cells, px, 130, 300, 280)
        # 색은 인덱스로 고릅니다. cells.index 는 칸마다 전체를 훑어 느리입니다.
        buckets: dict[str, list[str]] = {}
        for j, c in enumerate(cells):
            colr = col if flags[j] else "#e7edf2"
            x1, x2 = proj.x(c["lon0"]), proj.x(c["lon1"])
            y1, y2 = proj.y(c["lat1"]), proj.y(c["lat0"])
            buckets.setdefault(colr, []).append(
                f"M{fmt(x1)} {fmt(y1)}h{fmt(x2 - x1)}v{fmt(y2 - y1)}h{fmt(x1 - x2)}z")
        for k, v in sorted(buckets.items()):
            b.append(f'<path d="{"".join(v)}" fill="{k}"/>')
        bx, by = proj.x(meta["base"][0]), proj.y(meta["base"][1])
        b.append(circle(bx, by, 4, fill="#ffffff", stroke=INK, sw=1.6))
        items, _ = legend(px, 436, [(col, f"도달 가능 {sum(flags):,}칸"),
                                    ("#e7edf2", f"잠김 {len(flags) - sum(flags):,}칸")])
        b += items

    x3 = 700
    b.append(text(x3, 100, "경로 적분에서 잠긴 사유", size=15, weight="bold"))
    bars = [("소모품", r["lock_cons"], "#8c3b3b"), ("유산소", r["lock_aero"], "#b07d2b"),
            ("둘 다", r["lock_both"], "#6c5ce7"), ("경로 끊김", r["blocked"], "#5d6d7e")]
    mx = max(v for _, v, _ in bars) or 1
    for j, (lab, v, col) in enumerate(bars):
        y = 134 + j * 46
        b.append(text(x3, y, lab, size=12, fill=MUTED))
        b.append(rect(x3, y + 8, 200 * v / mx, 16, fill=col, rx=3))
        b.append(text(x3 + 200 * v / mx + 8, y + 21, f"{v:,}칸", size=12))
    b.append(rect(x3, 330, 236, 96, fill=PANEL, rx=8))
    b.append(text(x3 + 14, 354, "가른 판단", size=12, weight="bold"))
    b.append(text(x3 + 14, 374, "평지 가정은 두 배 넘게", size=11.5, fill=INK))
    b.append(text(x3 + 14, 392, "열어 줍니다. 경사·암석을 물린", size=11.5, fill=INK))
    b.append(text(x3 + 14, 410, "쪽을 기준으로 삼았습니다.", size=11.5, fill=INK))
    b += footer(40, 520, "grid.geojson · scripts/sortie_radius.py · scripts/path_integral.py",
                "fig6_reach_compare")
    write("fig6_reach_compare.svg", svg(W, H, b, "도달 가능 칸 비교"), out)


# ───────────────────────────── 실행 ─────────────────────────────
def build() -> dict:
    meta, cells = load_grid()
    out: dict[str, str] = {}
    fig_score_grid(meta, cells, out)
    fig_safety_layers(meta, cells, out)
    fig_biochain(out)
    fig_eva_timeline(out)
    fig_hr_regression(out)
    fig_reach_compare(meta, cells, out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="README 그림 생성 (SVG)")
    ap.add_argument("--check", action="store_true",
                    help="다시 만든 결과가 커밋본과 같은지만 확인합니다")
    args = ap.parse_args()

    figs = build()
    FIGS.mkdir(parents=True, exist_ok=True)
    diff = 0
    for name, body in sorted(figs.items()):
        p = FIGS / name
        old = p.read_text(encoding="utf-8") if p.exists() else None
        same = old == body
        if args.check:
            print(f"{'같음' if same else '다름':>4}  {name}  {len(body):>7,} 바이트")
            diff += 0 if same else 1
        else:
            p.write_text(body, encoding="utf-8", newline="\n")
            print(f"{'그대로' if same else '갱신':>4}  docs/figs/{name}  {len(body):>7,} 바이트")
    if args.check:
        print()
        if diff:
            print(f"FAIL — {diff}개 그림이 커밋본과 다릅니다. "
                  f"python scripts/make_figs.py 로 다시 만들 것.")
            return diff
        print(f"그림 {len(figs)}장 전부 커밋본과 같습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
