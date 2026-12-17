#!/usr/bin/env python3
"""NASA DONKI 우주기상 알림을 받아 데모용 SPE 시나리오로 변환.

하는 일
----
`/DONKI/notifications` 에서 최근 알림을 받아, 태양 플레어(FLR)와
태양 입자 이벤트(SEP) 계열만 골라 `data/donki_recent.json` 으로 저장합니다.
데모는 이 파일이 있으면 읽고, 없으면 기존 `data/donki_sample.json` 으로 폴백합니다.

주의
----
DONKI 는 지구 기준 관측·경보입니다. 화성에서의 도달 시각과 세기는 태양-행성 각도와
거리에 따라 달라지므로 그대로 적용할 수 없습니다. 이 스크립트는 "지구 기준 경보가
있었습니다"는 사실만 데모 시계로 옮기고, 세기는 `radiation.json` 의 실측 기반
`spe_spike_mSv` 를 그대로 씁니다. 저장 파일에도 같은 주의를 함께 적습니다.

실행
----
  python scripts/fetch_donki.py                  # 최근 30일
  python scripts/fetch_donki.py --days 90
  python scripts/fetch_donki.py --start 2024-05-01 --end 2024-05-15
  python scripts/fetch_donki.py --api-key <키>   # 기본값은 DEMO_KEY (시간당 호출 제한 있음)

이벤트가 0건이어도 정상입니다. 그 경우 `spe.active = false` 로 저장합니다.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys

# Windows 기본 코드페이지(cp949)에서 — 같은 문자가 깨지지 않게 합니다.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

REPO = Path(__file__).resolve().parents[1]
OUT_PATH = REPO / "data" / "donki_recent.json"
RAD_PATH = REPO / "data" / "radiation.json"
API = "https://api.nasa.gov/DONKI/notifications"

# 데모 SPE 구간으로 옮길 알림 종류. FLR=플레어, SEP=태양입자, CME=코로나질량방출
SPACE_WEATHER_TYPES = ("FLR", "SEP", "CME")


def fetch(start: str, end: str, api_key: str, timeout: int = 30) -> list[dict]:
    url = f"{API}?startDate={start}&endDate={end}&type=all&api_key={api_key}"
    req = urllib.request.Request(url, headers={"User-Agent": "marswalk-data-fetch"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"DONKI 응답 코드 {resp.status}")
        return json.loads(resp.read().decode("utf-8"))


def pick_events(items: list[dict]) -> list[dict]:
    """우주기상 계열 알림만 남기고 발행 시각 순으로 정렬."""
    picked = [x for x in items if (x.get("messageType") or "").upper() in SPACE_WEATHER_TYPES]
    return sorted(picked, key=lambda x: x.get("messageIssueTime") or "")


def to_spe(events: list[dict], spike_mSv: float, shield_pct: int) -> dict:
    """알림 종류에 따라 데모 SPE 구간을 정합니다.

    SEP(태양 입자 이벤트)와 FLR(플레어)은 피폭 급증과 직접 연결되므로 활성으로 둡니다.
    CME 는 코로나 질량 방출 관측이고 그 자체가 입자 피폭 경보는 아닙니다. CME 만 있으면
    주의 수준으로 기록하고 선량 급증은 적용하지 않습니다.
    """
    kinds = {(e.get("messageType") or "").upper() for e in events}
    radiation_kinds = kinds & {"SEP", "FLR"}
    if events and not radiation_kinds:
        latest = events[-1]
        return {
            "active": False,
            "onset_tick": 0,
            "duration_ticks": 0,
            "spike_mSv": spike_mSv,
            "shield_max_pct": shield_pct,
            "alert": "CME 관측 — 입자 피폭 경보 아님",
            "_note": (
                "조회 기간에 CME 알림만 있고 SEP/FLR 은 없습니다. CME 는 코로나 질량 방출 관측이라 "
                "그 자체로 선량 급증을 뜻하지 않습니다. 데모는 배경 선량만 적용하고 주의 표시만 남깁니다."
            ),
            "source_message": {
                "messageType": latest.get("messageType"),
                "messageIssueTime": latest.get("messageIssueTime"),
                "messageID": latest.get("messageID"),
            },
        }
    if not events:
        return {
            "active": False,
            "onset_tick": 0,
            "duration_ticks": 0,
            "spike_mSv": spike_mSv,
            "shield_max_pct": shield_pct,
            "alert": "경보 없음",
            "_note": "조회 기간에 FLR/SEP/CME 알림이 없습니다. 데모는 배경 선량만 적용합니다.",
        }
    # 활성 근거는 선량 급증과 직접 연결되는 SEP/FLR 중 가장 최근 알림으로 지목한다
    radiation_events = [e for e in events
                        if (e.get("messageType") or "").upper() in {"SEP", "FLR"}]
    latest = radiation_events[-1] if radiation_events else events[-1]
    return {
        "active": True,
        "onset_tick": 10,
        "duration_ticks": 30,
        "spike_mSv": spike_mSv,
        "shield_max_pct": shield_pct,
        "alert": "방사능 폭풍 — 복귀/차폐",
        "_note": (
            "SEP/FLR 알림이 있어 활성으로 둡니다. DONKI 지구 기준 알림을 데모 시뮬 틱 구간(onset~onset+duration)으로 옮긴 값. "
            "onset_tick 과 duration_ticks 는 데모 재생용 고정값이고 실제 도달 시각이 아닙니다. "
            "세기는 radiation.json 의 spe_spike_mSv 를 씁니다."
        ),
        "source_message": {
            "messageType": latest.get("messageType"),
            "messageIssueTime": latest.get("messageIssueTime"),
            "messageID": latest.get("messageID"),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DONKI 우주기상 알림 조회")
    ap.add_argument("--days", type=int, default=30, help="최근 N일 (기본 30)")
    ap.add_argument("--start", help="조회 시작일 YYYY-MM-DD")
    ap.add_argument("--end", help="조회 종료일 YYYY-MM-DD")
    ap.add_argument("--api-key", default="DEMO_KEY")
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    args = ap.parse_args()

    end = args.end or date.today().isoformat()
    start = args.start or (date.fromisoformat(end) - timedelta(days=args.days)).isoformat()

    rad = json.loads(RAD_PATH.read_text(encoding="utf-8"))
    spike = rad.get("spe_spike_mSv")
    spike_mSv = float(spike[0] if isinstance(spike, list) else spike or 1.2)
    shield_pct = int(rad.get("terrain_shielding_max_pct", 20))

    print(f"[DONKI] 조회 기간 {start} ~ {end}")
    try:
        items = fetch(start, end, args.api_key)
    except (urllib.error.URLError, urllib.error.HTTPError, RuntimeError, TimeoutError) as e:
        print(f"  조회 실패: {e}")
        print("  기존 파일을 유지합니다. 데모는 donki_sample.json 으로 폴백합니다.")
        return 1

    events = pick_events(items)
    print(f"  전체 알림 {len(items)}건, 우주기상 계열 {len(events)}건")
    for ev in events[-3:]:
        print(f"    {ev.get('messageType')} {ev.get('messageIssueTime')}")

    payload = {
        "_desc": "DONKI 우주기상 알림 조회 결과. 데모 SPE 구간 입력값.",
        "_source": f"NASA DONKI /notifications · type=all · {start} ~ {end}",
        "_caveat": (
            "지구 기준 관측·경보입니다. 화성에서의 도달 시각과 세기는 태양-행성 각도와 거리에 "
            "따라 달라지므로 그대로 적용할 수 없습니다. 데모는 경보 존재 여부만 반영합니다."
        ),
        "_fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "_query": {"startDate": start, "endDate": end, "type": "all"},
        "_counts": {"all": len(items), "space_weather": len(events),
                    "by_type": {t: sum(1 for e in events
                                       if (e.get("messageType") or "").upper() == t)
                                for t in SPACE_WEATHER_TYPES}},
        "event": ({"messageType": events[-1].get("messageType"),
                   "messageIssueTime": events[-1].get("messageIssueTime"),
                   "messageID": events[-1].get("messageID")} if events else None),
        "events_recent": [{"messageType": e.get("messageType"),
                           "messageIssueTime": e.get("messageIssueTime")}
                          for e in events[-10:]],
        "spe": to_spe(events, spike_mSv, shield_pct),
    }

    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    try:
        shown = args.out.relative_to(REPO)
    except ValueError:
        shown = args.out
    print(f"  저장: {shown}  (spe.active = {payload['spe']['active']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
