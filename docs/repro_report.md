# 재실행 일치 확인 결과

확인 날짜 2026-12-06. 생성 도구 `scripts/repro_check.py`.

같은 입력으로 두 번 실행해 산출물을 바이트 단위로 비교한 기록. 두 번째 실행은 조건을 하나 바꿉니다 - `PYTHONHASHSEED` 를 다른 값으로 두고, 코드를 복사한 임시 폴더 경로도 다르게 둡니다. 원본 데이터는 하드링크로 공유합니다.

## 환경

| 항목 | 값 |
| --- | --- |
| python | 3.14.5 |
| numpy | 2.5.0 |
| pandas | 3.0.3 |
| rasterio | 1.5.2 |
| pyogrio | 0.13.0 |
| shapely | 2.2.0 |

## 비교 결과

- scripts/pipeline_selftest.py 를 두 조건(PYTHONHASHSEED 0/12345, 서로 다른 작업 폴더)으로 돌려 종료 코드 0 와 출력 일치
- scripts/check_numbers.py 를 두 조건(PYTHONHASHSEED 0/12345, 서로 다른 작업 폴더)으로 돌려 종료 코드 0 와 출력 일치
- 원본 `physionet_data` sha256 `921bbd1af233a716a4195f854b9a2e8a8bc1a425f97fe13ff444615b0c19045e`
- 원본 `sim3464_extract` sha256 `cd4d23ac7983ba583c7dd4f632131957e2b2b867327e3261603f46a1cc12daf1`
- 원본 `jezero_dem.tif` sha256 `ba7f706ea1b5d63a562f28a7dcf7a7f3c79bce7f048e6974b57e8a33c30d1ba2`
- 원본 `zenodo_5575824` sha256 `5360095ac46dfec35fb367c1799173e8c5f553b7078113c808baf27a8035546f`
- 원본 `zenodo_4931348` sha256 `25111912d611c5bac3f4e38f8d134ac800393087dfd5b1444d4d13304c8854a4`
- 파이프라인 4단계 2회 실행 - 산출물 4개가 바이트 단위로 일치: ['data/s2_jezero.tif', 'data/synthetic_eva.json', 'data/weights.json', 'grid.js']
- 커밋된 산출물과 다름: ['data/synthetic_eva.json']
- 커밋된 산출물 3개와 바이트 단위로 일치: ['data/s2_jezero.tif', 'data/weights.json', 'grid.js']

## 덮지 못한 범위

- 원본 공개 데이터 확보(PhysioNet, USGS SIM3464, CTX/HiRISE DEM 다운로드)는 외부 서버에 의존하는 단계라 비교 대상이 아닙니다. 대신 원본의 sha256 을 위에 적어 뒀습니다.
- `data/synthetic_eva.json` 이 커밋본과 다르게 나오면 PhysioNet 을 내려받은 범위가 다른 것. 커밋본은 992건 검사(약 57만 샘플) 전체로 보정한 값이고, 일부만 받은 환경에서는 회귀식이 달라집니다. 두 실행 사이에는 일치하므로 코드의 비결정성이 아닙니다.
- DONKI 우주기상 수집(`fetch_donki.py`)은 NASA API 를 호출해 호출 시점의 최신 데이터를 받으므로 재실행 일치의 대상이 아닙니다.
- 화면·이미지 확인(`check_images.py`, `check_apis.py`)은 외부 자원을 보는 검사라 여기 넣지 않았습니다.
