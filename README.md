# MARSWALK, 화성 Jezero EVA 데이터

[![MARSWALK 한 장 요약 슬라이드](docs/figs/portfolio_slide.jpg)](docs/figs/portfolio_slide.jpg)

화성 Jezero 크레이터 도보 선외활동(EVA, Extra-Vehicular Activity)의 목적지 선정과 복귀 안전 판단에 쓰는 격자 데이터, 생체 모델 상수

> **NASA Space Apps Challenge Seoul 2026 · Tech Innovator Recognition** (팀 team-navis). 이 저장소는 그중 데이터·모델 파트.

**생체신호 실측을 지형 판단으로 잇는 것이 이 저장소의 중심입니다.** PhysioNet 트레드밀 최대운동검사
검사 992건 중 981건(567,793샘플)으로 심박 회귀를 보정하고(`HR = 70.5 + 113.2·%VO₂`, R² = 0.77), Pandolf 대사율
모델에서 산소 소모율과 복귀 가능 반경까지 한 체인으로 연결했습니다. 경사가 바뀌면 대사율이 바뀌고,
대사율이 바뀌면 산소가 더 들고, 산소가 줄면 갈 수 있는 거리가 줄어 목적지가 잠긴다
([생체 모델 체인](#생체-모델-체인)).

상수와 공식은 전부 공개 데이터와 문헌에서 출처를 달았고, 고도·슈트 질량 같은 가정은 민감도를
따로 확인했습니다([altitude_effect_check](docs/altitude_effect_check.md),
[suit_mass_impact](docs/suit_mass_impact.md)). 격자와 상수, 지도 데모를 전부 공개 데이터로 만든 저장소.

**핵심 결과: 기지 5km 안을 160m 격자 3,067칸으로 깔고 칸마다 생명점수 0\~100 산출. 복귀선·경사·교신 음영(584칸)·피폭·심박 모델을 공개 데이터로 채움**

모든 기준값은 공개 데이터와 문헌만으로 정한 초기값이며 현장 검증은 없습니다.

![생명점수 격자](docs/figs/fig1_score_grid.svg)

**그림 1. 생명점수 격자.** 점수가 높은 칸은 북서쪽 델타 전선에 몰려 있고, 기지 둘레는
21.6\~30점이 1,927칸으로 가장 많습니다. 핀 점수는 파일의 추정값이 아니라 그 자리의 격자 칸을
조회한 값. 그림 6장은 모두 `scripts/make_figs.py` 가 저장소 데이터에서 그리고,
`scripts/check_figs.py` 가 그림 안 숫자를 다시 계산해 대조합니다([그림](#그림)).

- 팀 team-navis 가 NASA Space Apps Challenge 2026 (Seoul) 에 낸 작업 중 데이터 파트.
  - 팀 출품작 Areographic 이 **Tech Innovator Recognition** 을 받았습니다(팀 저장소: [team-navis/Areographic](https://github.com/team-navis/Areographic)).
  - 이 저장소 작성자가 데이터 수집, 정제, 격자 산출을 맡았습니다.
  - 메인 3D 데모는 팀 저장소에 있고 이 저장소에는 없습니다.
- 표기 규칙: (코드) 는 이 저장소의 파일(`grid.geojson`, `data/*.json`, `scripts/*.py`, `marswalk_grid_demo.html`)에서 직접 확인하거나 다시 계산한 값. (기록) 은 기존 문서에만 남아 있고 원본 데이터나 계산 파일이 저장소에 없어 다시 계산하지 못한 값. (재실행 확인) 은 원본 데이터가 저장소에 없어 (코드) 로 두지 못하지만, 원본을 내려받아 저장소의 스크립트로 다시 돌려 같은 값이 나오는 것을 확인한 값 — 확인한 날짜와 명령을 함께 적습니다.
- 초기값: 공개 데이터나 문헌만으로 정한 기준값을 뜻합니다. 현장 검증을 거치지 않았습니다.
- 최신 갱신: 2026-11-15. 생명점수가 S1, S2 실데이터로 채워져 전 칸에 점수가 있습니다.

## 배경

도보 EVA 한 번에 필요한 판단은 둘이고, 이 저장소는 둘을 섞지 않습니다.

| 판단 | 묻는 것 | 이 저장소의 산출 | 입력 데이터 |
|---|---|---|---|
| 목적지 가치 | 어디가 과학적으로 볼 만한가 | 생명점수(Biosignature Score) 격자 0\~100 | CRISM 광물맵 · USGS 지질맵 · Perseverance 트래버스 |
| 복귀 안전 | 거기까지 다녀올 수 있는가 | 복귀 반경 · 경사 · 교신 음영 · 피폭 · 심박 | CTX DEM · THEMIS 열관성 · 아폴로 PLSS 소모품 · PhysioNet 심박 |

- 과학 점수와 안전은 섞지 않습니다. 안전 레이어는 점수에 더하지 않고 게이트와 경로 비용으로만 씁니다.
- 앱은 추천과 경고만 하고 최종 go/no-go 는 우주인이 판단하는 것으로 설계했습니다.
- 땅 쪽 데이터와 사람 쪽 데이터는 한 체인으로 이어집니다. 경사가 바뀌면 대사율과 산소 소모율이 바뀌고, 산소 잔량이 복귀 반경을 정하고, 복귀 반경이 갈 수 있는 칸을 정합니다.

![생체 모델 체인](docs/figs/fig3_biochain.svg)

**그림 2. 생체 모델 체인.** 왼쪽 상수를 하나 바꾸면 오른쪽 반경까지 값이 내려갑니다.
기본 프로필에서 경사 0°와 13°의 차이는 대사율 432 W 대 1,047 W, 심박 117 bpm 대 184 bpm.
13°가 유산소 지속 한계(%VO₂ = 1.00)이고, 통행을 끊는 규칙은 따로 25° 초과입니다.

### EVA 한 번의 흐름

데모가 보여주는 EVA 한 번을 장면 순서로 정리했습니다.

| 장면 | 일어나는 일 | 근거 데이터 | 확인 |
|---|---|---|---|
| 1. 지도 표시 | 기지 5km 안이 3,067칸(칸 약 160m)으로 깔리고 칸마다 생명점수 0\~100 이 표시됩니다. 20점대가 1,927칸으로 가장 많고 델타 전선 핀은 80.9점 | CRISM 광물맵(S1), USGS 지질맵(S2), Perseverance 트래버스(S5) | (코드) |
| 2. 목표 선택 | 84점 칸이 과학적으로 1순위. 점수는 가치만 나타내고 도달 가능 여부는 별도 판단 | `grid.js` | (코드) |
| 3. 경로 탐색 | A\* 가 경사와 암석 피복에 비용을 매겨 경로를 고릅니다. 직선 경로 경사 22.7°, 우회 경로 11.2° | CTX DEM 20m, THEMIS 열관성 | 경로 비교는 (기록), 격자 최대 경사 22.7° 와 델타 전선 칸 경사 11.2° 는 (코드) |
| 4. 출발 | 경사 5°, 하중 20kg 에서 심박 143 bpm | Pandolf 대사율, 심박식 | (코드) |
| 5. 급경사 | 12° 에서 179 bpm, 15° 와 25kg 에서 186 bpm(최대심박 상한), %VO₂ 1.15. 산소 소모율 2.87 에서 3.46 L/min 으로 증가 | `data/synthetic_eva.json` | (코드) |
| 6. 복귀선 수축 | 소모품이 줄면 왕복 가능 반경이 줄고 반경 밖 목적지는 잠긴다 | walk-back 모델 | (코드) 소모품 4종 중 최소값 기준 |
| 7. 교신, 피폭 | 지형에 가린 칸은 `comm=shadow` 로 표시(584칸). 피폭은 기준 0.64 mSv/day 로 누적 | DEM 시선 판정, Curiosity RAD | (코드) |
| 8. 복귀 | 걸은 거리가 복귀 반경에 닿으면 자동 귀환으로 전환. 경사 2°, 하중 15kg 에서 125 bpm | walk-back 모델, 심박식 | (코드) |

## 데이터

### 공개 원본

대용량 원본은 `.gitignore` 로 제외했고 저장소에는 파생물만 들어 있습니다. 재취득 링크는 [`docs/6_raw_downloads.md`](docs/6_raw_downloads.md) 에 있습니다.

| 원본 | 내용 | 형식 | 재현 시 경로 | 출처, 라이선스 |
|---|---|---|---|---|
| CRISM 광물맵 | MRO 가시, 근적외 분광계로 Jezero 광물을 분류한 맵 | 래스터 | `zenodo_5575824/jezeroFinal.tif` | Parente, Itoh, Saranathan, Zenodo 5575824, CC-BY-4.0 |
| USGS SIM 3464 지질맵 | Jezero, Nili Planum 지질 유닛 폴리곤 (약 349MB `.gdb`) | 벡터 | `sim3464_extract/sim3464_JezeroNili_FINAL/Geodatabase/Nili.gdb` | Sun & Stack 2020 |
| Jezero CTX DEM 20m | MRO Context Camera 스테레오 고도모델 (약 90MB) | 래스터 | `jezero_dem.tif` | USGS Astrogeology |
| THEMIS 열관성 | Mars Odyssey 열적외 영상 기반 열관성 맵 (약 1.7MB) | 래스터 | `zenodo_4931348/Jezero_Thermal_Inertia_v1.tiff` | Edwards & Buz 2021, Zenodo 4931348, CC-BY-4.0 |
| PhysioNet 트레드밀 최대운동검사 | 심박, VO₂, 속도 동시 기록. 검사 992건 중 10샘플 이상인 981건 사용, 567,793샘플 (재실행 확인) | 시계열 CSV | `physionet_data/` | Mongin 외 2021, DOI 10.13026/7ezk-j442, PhysioNet Contributor Review Health Data License 1.5.0 |

### 저장소에 포함된 파생 데이터

| 파일 | 내용 | 확인 |
|---|---|---|
| `grid.geojson` | 최종 격자 GeoJSON. 3,067칸, `cell_m` 160, 기지 좌표 (77.45°E, 18.44°N) | (코드) |
| `grid.js` | 같은 격자의 `window.GRID` 전역판. 내용이 `grid.geojson` 과 동일합니다 | (코드) |
| `data/s2_jezero.tif` | SIM 3464 를 S2 0\~4 로 재코딩한 래스터(약 94KB). 이 파일이 있으면 349MB 원본 없이 격자 재생성 가능 | 파일 존재만 확인 |
| `data/synthetic_eva.json` | 보정 심박식과 Pandolf 로 합성한 EVA 6스텝 | (코드) |
| `data/weights.json` | 지표 순위와 ROC/RS 가중치 | (코드) |
| `data/crew_spec.json`, `consumables.json`, `radiation.json`, `equipment.json` | 모델 상수(문헌값) | 파일 수록 값 |

격자 칸의 속성은 `slope_deg`, `comm`, `S1`\~`S5`, `score`, `rock` . 필드와 타입은 [`docs/12_api_data_spec.md`](docs/12_api_data_spec.md) 에 정리돼 있습니다.

### 처리 과정

| 원본 | 정제, 변환 | 산출 | 스크립트 |
|---|---|---|---|
| USGS SIM 3464 | 지질 유닛명을 퇴적, 델타 맥락 기준 S2 0\~4 로 재코딩한 뒤 50m 해상도로 래스터화 | `data/s2_jezero.tif` | `scripts/make_s2.py` |
| CRISM 광물맵 | 광물 분류 색을 S1 점수(1, 3, 4)로 변환. 미식별(검정), 배경(흰색)은 null | S1 레이어 | `scripts/build_grid.py` |
| CTX DEM 20m | 경사 `slope_deg` 계산, 안테나 높이 15m 가정의 시선 판정으로 `comm` 산출 | 경사, 교신 레이어 | `scripts/build_grid.py` |
| THEMIS 열관성 | 열관성(TI)을 암석 피복 `rock` 0\~1 로 변환. TI 150 이하 0, 350 에서 0.5, 1200 에서 1.0 인 2구간 선형 | 경로 비용 레이어 | `scripts/build_grid.py` |
| PhysioNet 트레드밀 | 검사별 VO₂ 95퍼센타일을 개인 최대로 보고 %VO₂ 로 정규화. 심박 40\~220 bpm, VO₂>0 구간만 사용. 유효 샘플 10개 미만 검사 제외. 1차 회귀로 심박식 보정 | `data/synthetic_eva.json` | `scripts/calibrate_hr.py` |
| 지표 순위(문헌) | Barron ROC 공식과 Rank Sum 공식으로 가중치 계산 | `data/weights.json` | `scripts/gen_biosignature.py` |

- 정렬: 해상도와 좌표계가 다른 래스터를 공통 격자(3,067칸, 칸 약 160m, 기지 5km 클립)로 리샘플해 한 칸에 모든 속성이 들어가게 했습니다.
- 결측 처리: 결측 칸을 채우지 않습니다. 생명점수는 투입된 지표만 가중 재정규화해 계산하고, 커버리지와 점수를 따로 보고합니다.
- S2 재코딩표, CRISM 색 대 S1 대응, 열관성 구간값은 문헌으로 정한 초기값.
- 지상 관측 반영: Perseverance 착륙 후 Jezero 바닥이 화성암(Máaz, Séítah)으로 확인돼 `Jezero floor unit` 의 S2 를 2 에서 1 로 낮췄습니다(`scripts/make_s2.py` 의 `NAME2S2`).

데이터셋별 출처와 라이선스 점검은 [`docs/2_sources.md`](docs/2_sources.md), [`COMPLIANCE_CHECK.md`](COMPLIANCE_CHECK.md) 에 있습니다.

## 방법

### 생명점수

칸마다 과학지표 Sᵢ(0\~4)를 가중합해 0\~100 으로 환산합니다.

```
score = Σ(wᵢ·Sᵢ, 투입된 i) / Σ(wᵢ, 투입된 i) / 4 × 100     # 가용 지표만 재정규화
```

가중치 숫자는 직접 고르지 않습니다. 지표 순위만 문헌(iMOST, Hartz & George 2022)으로 정하고 숫자는 Barron ROC 공식으로 계산합니다.

| 지표 | 순위 | ROC 가중치 (코드) | RS 가중치 (코드) | 입력 데이터 | 상태 |
|---|---|---|---|---|---|
| S1 함수/점토광물 | 1 | 0.457 | 0.333 | CRISM 광물맵 | 실데이터 투입 |
| S2 퇴적, 델타 맥락 | 2 | 0.257 | 0.267 | USGS SIM 3464 | 실데이터 투입 |
| S4 물 활동 | 3 | 0.157 | 0.200 | CRISM 수화신호, 수로/델타 지형 | 설계 완료, 미적용 |
| S3 보존성 염류 | 4 | 0.090 | 0.133 | THEMIS/CRISM 염류 | 설계 완료, 미적용 |
| S5 로버 현장 근접 | 5 | 0.040 | 0.067 | Perseverance 트래버스 웨이포인트(MMGIS) | 실데이터 투입 |

- 현재 점수의 분모는 S1 과 S2 가중치 합 0.714 . S1 이 없는 칸은 S2 만으로 계산합니다.
- S4 를 투입하지 않은 이유: S1(점토)과 S2(델타)가 모두 물로 형성, 퇴적된 지표라 별도로 넣으면 같은 신호를 두 번 셉니다.
- S3 를 투입하지 않은 이유: Jezero 는 염류가 드물어 변별력이 낮습니다.
- 번호 규약: 코드 기준 S4 가 물 활동(순위 3), S3 가 염류(순위 4).
- 가중치 프리셋 3종(과학권장, 물추적, 검증우선)이 `data/weights.json` 의 `presets_rank` 에 들어 있습니다.

상세 설계는 [`docs/7_biosignature_design.md`](docs/7_biosignature_design.md) 에 있습니다.

### 안전 레이어

점수가 100 이어도 복귀선 밖이면 추천하지 않는 구조.

| 레이어 | 입력 | 쓰는 방식 |
|---|---|---|
| 경사 `slope_deg` | CTX DEM 20m | 25° 초과 칸 통행 차단(초기값). A\* 비용에 대사율 가중으로 반영 |
| 교신 `comm` | 같은 DEM, 안테나 높이 15m 가정(초기값) 시선 판정 | 음영 칸 표시. 데모에서는 음영 칸에 지형 차폐를 적용해 선량을 줄입니다 |
| 암석 피복 `rock` | THEMIS 열관성 | A\* 간선비용 `×(1+2·rock)`. 하드 차단은 경사가 담당 |
| 복귀선 | 산소 잔량 | 반경 밖 목적지 잠금 |

![안전 레이어](docs/figs/fig2_safety_layers.svg)

**그림 3. 안전 레이어 세 겹.** 교신 음영 584칸은 북서쪽에 몰려 있어 점수가 높은 칸과
겹칩니다. 과학 가치와 교신이 상충하는 자리. 경사는 격자 최대 22.7°라 25° 차단 규칙에
걸리는 칸이 0이고, 실제로 칸을 잠그는 것은 차단 규칙이 아니라 유산소 한계와 소모품입니다.

### 생체 모델 체인

```
경사(DEM) + 하중      →  대사율 M_W (Pandolf)        [NASA JSC EVA traverse 모델]
M_W                   →  산소 소모율 O2_rate         [산소 1L ≈ 20.9 kJ → M_W/348]
O2_rate / VO2abs      →  운동강도 %VO₂               [VO2peak 37.5 ml/kg/min, ISS 승무원]
%VO₂                  →  심박 HR, 체력 stam          [PhysioNet 트레드밀 실측 보정]
산소 잔량             →  왕복 복귀 반경 → 지점 잠금  [walk-back 모델]
```

| 단계 | 공식 | 상수, 출처 | 구현 위치 |
|---|---|---|---|
| 대사율 | `M_W = 1.5·M + 2.0·(M+L)·(L/M)² + η·(M+L)·(1.5·v² + 0.35·v·G·g_mars)` | `M=80`, `η=2.0`(레골리스를 모래로 근사), `g_mars=0.38`. Pandolf 1977, NASA JSC | `calibrate_hr.py`, 데모 |
| 산소 | `O2_rate = M_W / 348` (L/min), 탱크 500 L | 산소 1L ≈ 20.9 kJ | `calibrate_hr.py`, 데모 |
| 운동강도 | `%VO₂ = O2_rate / VO2abs`, `VO2abs = 37.5·80/1000 = 3.0 L/min` | ISS 남성 평균 VO2peak, NTRS 20220014309 | `calibrate_hr.py`, 데모 |
| 심박 | `HR = 70.5 + 113.2·%VO₂`, 상한 `HRmax = 220−34 = 186` | PhysioNet 실측 회귀, R²=0.77 (재실행 확인) | `calibrate_hr.py`, 데모 |
| 체력 | `%VO₂ > 0.35` 이면 스텝당 `−14·(%VO₂−0.35)`, 아니면 `+8·(0.35−%VO₂)`, 0\~100 범위 | 지속가능 강도 VO2peak 30\~40%, W′BAL | 데모 |
| 복귀 반경 | 소모품 4종(산소·냉각수·CO2·배터리)의 남은시간을 각각 구하고 가장 짧은 것으로 `반경 = 현재거리 + (남은시간 − 귀환소요) × 분당보행거리 / 2` | 예비분 15%, 2 로 나누는 것은 왕복. 기본 하중에서는 냉각수가 제약(회차 276m), 하중이 커지면 산소가 제약으로 바뀝니다 | 데모 |
| 피폭 | `dose += (0.64/1440)·shF·Δt`, 음영 칸 `shF = 0.8`, SPE 활성 구간에 `+1.2 mSv·shF` | Curiosity RAD(Hassler 2014), 지형 차폐 최대 약 19%(Guo 2026) | 데모 |

체력 임계 0.35, 예비분 15%, 차폐율 20%, 왕복 한도 2,000m 는 문헌으로 정한 초기값. 모델 6종의 입출력과 상수는 [`docs/1_model_spec_handoff.md`](docs/1_model_spec_handoff.md) 에 있습니다.

### 심박식 보정

우주인의 실시간 생체 피드는 공개 데이터가 없습니다. 그래서 지상 운동생리 실측으로 심박과 운동강도의 관계만 보정하고, 화성 조건(중력, 하중, 경사)은 Pandolf 식으로 계산하도록 역할을 나눴습니다. 심박과 %VO₂ 의 관계가 중력과 무관하다는 가정에 기대는 분리.

- 사용 데이터: PhysioNet 트레드밀 최대운동검사. Mongin D, García Romero J, Alvero Cruz JR (2021), 말라가대 운동생리학 실험실. DOI [10.13026/7ezk-j442](https://doi.org/10.13026/7ezk-j442).
- 정제: 검사별 VO₂ 95퍼센타일로 %VO₂ 정규화, 심박 40\~220 bpm 과 VO₂>0 구간만 사용, 유효 샘플 10개 미만 검사 제외, 회귀는 %VO₂ 0.1 초과 1.2 이하 구간에서 수행 (코드, `scripts/calibrate_hr.py`).
- 보정 결과: `HR = 70.5 + 113.2·%VO₂`, R²=0.77, 검사 992건 중 10샘플 이상인 981건 사용, 567,793샘플.
  - 원본은 저장소에 담지 않았지만, **내려받아 회귀를 다시 돌려 계수와 R² 가 같게 나오는 것을 확인했습니다**(2026-12-07).
  - 계수 자체는 `data/crew_spec.json`, `data/synthetic_eva.json`, 데모의 `HR_A`, `HR_B` 에 들어 있습니다.
- %VO₂ 는 **검사별 VO₂max 로 정규화합니다**. 모아 놓은 `test_measure.csv` 를 파일 하나짜리 검사로 보면 전체에서 VO₂max 를 한 번만 잡아 사람별 차이가 사라지고 R² 가 0.58 로 떨어집니다. `ID_test` 열로 묶습니다(9번 판단 기록).
- 보정 전 데모가 쓰던 식은 `70 + 116·%VO₂` 였습니다 (기록, 스크립트 출력 문구에 남아 있습니다).

![심박 회귀](docs/figs/fig5_hr_regression.svg)

**그림 4. 심박 회귀와 상한.** 회귀선은 %VO₂ 1.02 부근에서 HRmax 186 bpm 에 닿아 평평해집니다.
그 위로는 심박만으로 부하를 더 가르지 못하므로, 지속 가능 판정은 심박이 아니라 %VO₂ 로 합니다.

### 다중 소모품 복귀 한계와 소모품별 소모율

복귀 한계를 산소 하나가 아니라 소모품 4종 중 가장 먼저 바닥나는 것(`min`)으로 정하는 설계. 용량 데이터는 `data/consumables.json` 에 있고, 지도 데모에는 아직 산소 기준만 구현돼 있습니다.

| 소모품 | 용량 (아폴로 15\~17 PLSS, `data/consumables.json`) | 소모율 산정 (코드) |
|---|---|---|
| 산소 | 1430 psi (사용 가능 1.18 lb, 공칭값 역산) | 대사 에너지 → 산소 소비량. 산소 1 L 당 20.9 kJ, 밀도 1.429 g/L |
| 냉각수 | 5.2 L (11.5 lb) | 버릴 열(대사열 + 전장 발열 48.75 W) / 승화 잠열 1,220 BTU/lb |
| CO₂ 스크러버 (LiOH) | 3.12 lb | 산소 소비량 × (44/32) × 호흡지수 0.9, 흡수 용량 3.12 × 0.919 × 이용률 0.85 |
| 배터리 | 390 Wh | 대사율과 무관한 일정 전력 48.75 W |

- 처음에는 산소·냉각수·CO₂ 에 공표 지속시간 곡선 하나를 같이 적용했습니다(930 BTU/hr 에서 8h, 1200 에서 6h, 1600 에서 5h. NTRS 20150009506).
  - 그러면 세 소모품이 서로 구분되지 않아, 기본 하중에서 제약이 냉각수로 나오고 복귀 시 산소가 45.7% 남았습니다.
  - 소모품별 소모율로 바꾸자 산소가 제약이 되고 예비분(15%)까지 씁니다.
  - 회차 거리는 276 m 에서 258 m 로 짧아집니다.
  - 경위는 [`docs/14_troubleshooting.md`](docs/14_troubleshooting.md) 10번, 계산 근거는 [`docs/13_data_plan.md`](docs/13_data_plan.md) B3 에 있습니다.
- 용량과 물리 상수만으로 계산한 값이 공표 곡선과 맞습니다. 1,100 BTU/hr 에서 모델 6.76h 대 공표 6.74h 로 오차 0.3% (코드, `scripts/consumable_rates.py`).
- 저강도(700 BTU/hr)에서는 배터리가, 930 BTU/hr 이상에서는 산소가 한계를 정합니다. 냉각수와 CO₂ 는 1,400 BTU/hr 부근에서 교차합니다 (코드).
- 복귀 반경은 목적지 작업 시간을 먼저 떼어 두고 구합니다.
  - EVA 는 걸어갔다 오는 활동이 아니라 목적지에서 작업하는 활동이고 그 시간에도 소모품이 줄어듭니다.
  - 실제 축척에서 공구만 든 경우 작업 0분이면 반경 7,714 m 로 격자(기지 거리 최대 5,061 m)를 덮지만, 작업 180분이면 4,311 m 로 줄어 **782칸(25.5%)** 이 잠깁니다.
  - 수트 48 kg 을 포함하면(하중 68 kg) 작업 0분에서도 4,289 m 로 826칸(26.9%)이 잠깁니다 (코드, `scripts/sortie_radius.py`).
  - 데모는 `?station=180` 으로 지정합니다.
- 아폴로 12 텔레메트리의 항목별 잔여시간: 산소 2.2h, 냉각수 2.4h, CO₂ 2.1h, 전력 0.72h (NTRS 19720019460, `data/consumables.json`).
- 소모품별 분당 소모량 실측값은 없습니다. LiOH 이용률 0.85 와 전장 발열 48.75 W 는 가정값이고, 텔레메트리의 세 소모품 상대 순서(CO₂ < 산소 < 냉각수)까지는 재현하지 못합니다. 저강도에서 전력이 먼저 바닥나는 구조만 일치합니다.
- 피폭의 고도 보정 `altF = 1 + 고도/5000` 도 설계 문서에만 있고 데모에는 들어 있지 않습니다.

## 결과

### 생명점수 격자

`grid.geojson` 을 읽어 다시 집계한 값. 모두 (코드).

| 항목 | 채워진 칸 | 최소 / 평균 / 최대 | 분포 |
|---|---|---|---|
| S1 | 2,488 / 3,067 (81.1%) | 1 / 2.04 / 4 | 1점 1,396칸, 3점 690칸, 4점 402칸, null 579칸 |
| S2 | 3,067 / 3,067 (100%) | 0.2 / 1.44 / 4.0 | 반올림 기준 0점 9칸, 1점 2,526칸, 2점 74칸, 3점 70칸, 4점 388칸 |
| S5 | 3,067 / 3,067 (100%) | 0 / 0.41 / 4 | 4점 29칸(≤50m), 3점 95칸(≤150m), 2점 204칸(≤400m), 1점 461칸(≤1km), 0점 2278칸 |
| S3, S4 | 0 | 없음 | 전 칸 null |
| score | 3,067 / 3,067 (100%) | 21.6 / 40.6 / 100 | 아래 표 |

| score 구간 | 20점대 | 30점대 | 40점대 | 50점대 | 60점대 | 70점대 | 80점대 | 90점대 | 100점 |
|---|---|---|---|---|---|---|---|---|---|
| 칸 수 | 1,927 | 28 | 7 | 346 | 250 | 241 | 172 | 94 | 2 |

- Jezero floor 의 S2 를 2 에서 1 로 낮추기 전 평균은 51.3 이었습니다 (기록).

### 데모 핀 4개

핀 점수는 그 위치에서 가장 가까운 격자 칸의 score 를 읽은 값. 반경 800m 안에 점수 칸이 없을 때만 파일의 추정값으로 대체합니다. 아래는 핀 좌표에 가장 가까운 칸을 직접 조회한 결과 (코드).

| 핀 | score | S1 | S2 | S5 | 로버 거리 | 경사 | 교신 | rock |
|---|---|---|---|---|---|---|---|---|
| 델타 전선 | 80.9 | 3 | 4.0 | 1 | 697 m | 11.2° | clear | 0.19 |
| Cheyava 방향 | 23.7 | 1 | 1.0 | 0 | 1566 m | 1.3° | clear | 0.07 |
| Hawksbill Gap | 26.3 | 1 | 1.0 | 2 | 220 m | 1.9° | clear | 0.1 |
| Séítah | 29.3 | 1 | 1.5 | 1 | 868 m | 1.8° | shadow | 0.14 |

### 안전 레이어

| 항목 | 값 | 확인 |
|---|---|---|
| 경사 `slope_deg` | 0.5 / 3.1 / 22.7° (최소 / 평균 / 최대), 25° 초과 칸 0개 | (코드) |
| 교신 `comm` | clear 2,483칸, shadow 584칸 | (코드) |
| 암석 피복 `rock` | 0.00 / 0.14 / 0.32 (최소 / 평균 / 최대), 전 칸 채워져 있습니다 | (코드) |
| A\* 경로 | 델타 전선까지 직선 22.7°, 우회 11.2° | (기록) |

### 합성 EVA 시계열

`data/synthetic_eva.json` 의 값이고, 같은 식으로 다시 계산해 일치함을 확인했습니다 (코드). 보행 속도는 1.0 m/s 고정.

| t (분) | 경사 | 하중 | 대사율 | %VO₂ | 심박 | 산소 소모 | 지속 플래그 | 비고 |
|---|---|---|---|---|---|---|---|---|
| 0 | 5° | 20 kg | 665 W | 0.64 | 143 bpm | 1.91 L/min | 가능 | 완경사 출발 |
| 10 | 12° | 20 kg | 998 W | 0.96 | 179 bpm | 2.87 L/min | 가능 | 오르막 진입, VO2peak 근접 |
| 20 | 15° | 25 kg | 1,204 W | 1.15 | 186 bpm | 3.46 L/min | 불가 | 최대심박 상한, 작업 분할과 휴식 신호 |
| 30 | 5° | 25 kg | 700 W | 0.67 | 146 bpm | 2.01 L/min | 가능 | 경사 완화로 회복 |
| 40 | 8° | 20 kg | 806 W | 0.77 | 158 bpm | 2.32 L/min | 가능 | 복귀 구간 |
| 50 | 2° | 15 kg | 500 W | 0.48 | 125 bpm | 1.44 L/min | 가능 | 기지 접근 |

- 20분 스텝의 강도(3.46 L/min)를 유지하면 500 L 탱크는 약 2.4시간에 소진됩니다 (코드, 500/3.46/60). 같은 거리라도 급경사 경로에서는 복귀 반경이 더 빨리 줄어듭니다.

![합성 EVA 시계열](docs/figs/fig4_eva_timeline.svg)

**그림 5. 합성 EVA 6스텝.** 경사 15°·하중 25 kg 스텝에서 심박이 상한에 닿고 %VO₂ 가 1.15 로
한계를 넘습니다. 경사가 5°로 돌아오면 심박은 146 bpm 으로 떨어집니다. 하중보다 경사가 먼저
판정을 가른다는 것이 이 여섯 점에서 보입니다.

### 대원 제원과 기타 상수

| 항목 | 값 | 출처 (파일) |
|---|---|---|
| 체중 | 80 kg | 대표값 (`data/crew_spec.json`) |
| 나이 | 34 | NASA 후보 평균, NTRS 20240001630 (`data/crew_spec.json`) |
| VO2peak | 37.5 ml/kg/min | ISS 남성 평균, NTRS 20220014309 (`data/crew_spec.json`) |
| 기준 선량 | 0.64 mSv/day | Curiosity RAD, Hassler 2014 (`data/radiation.json`) |
| SPE 스파이크 | 1.2\~19.5 mSv | RAD 순항 SPE 관측 (`data/radiation.json`) |
| 지형 차폐 최대 | 20% (실측 최대 19%) | Guo 2026 (`data/radiation.json`) |
| 기본 하중 L | 20 kg | 아폴로 11 지질공구 총질량 22.9 kg 수준 (`data/equipment.json`) |

### 개인 프로필로 바꿔 돌리기

위 표의 체중·나이·VO2peak 은 대표값이고, 사람이 바뀌면 체인 전체가 따라 바뀌어야 합니다.
`calibrate_hr.py` 에 인자로 뺐습니다.

```bash
# 기본값(체중 80kg · 34세 · VO2peak 37.5) — 이전과 같은 결과가 나온다
python scripts/calibrate_hr.py

# 사람에 맞춰 다시 계산. 기본 파일을 덮지 않게 --out 을 따로 준다
python scripts/calibrate_hr.py --mass 55 --age 28 --vo2peak 42     --out data/synthetic_eva_p55.json

# 지형이 더 거칠다고 보는 경우
python scripts/calibrate_hr.py --eta 2.5 --out data/synthetic_eva_rough.json
```

모델 체인에 실제로 들어가는 값은 네 개.

| 인자 | 어디에 들어가나 | 효과 |
|---|---|---|
| `--mass` | Pandolf 의 체중 항 `M`, 그리고 `VO2abs = VO2peak·M/1000` | 대사율과 분모에 동시에 들어갑니다 |
| `--vo2peak` | `VO2abs` | %VO₂ 의 분모. 같은 산소 소모율이라도 체력이 좋으면 강도가 낮게 나옵니다 |
| `--age` | `HRmax = 220 − 나이` | 보정식 외삽을 끊는 상한 |
| `--eta` | Pandolf 의 지형 계수 `η` | 레골리스를 모래로 근사한 2.0 이 기본값 |

경사 15°, 하중 25kg 한 지점에서 프로필만 바꾼 결과.

| 프로필 | 대사율 | 산소 | %VO₂ | 심박 |
|---|---|---|---|---|
| 기본 80kg · 34세 · VO2peak 37.5 | 1,204 W | 3.46 L/min | 1.15 | 186 bpm |
| 55kg · 28세 · VO2peak 42 | 926 W | 2.66 L/min | 1.15 | 192 bpm |
| 95kg · 45세 · VO2peak 30 | 1,374 W | 3.95 L/min | 1.39 | 175 bpm |
| 기본 + 지형계수 2.5 | 1,470 W | 4.22 L/min | 1.41 | 186 bpm |

**체중만 보면 안 되는 이유가 이 표에 있습니다.** 55kg 은 대사율이 1,204 W 에서 926 W 로 23% 내려가는데
%VO₂ 는 1.15 로 같습니다. 체중이 줄면 대사율도 줄지만 `VO2abs = VO2peak·체중` 도 같이 줄어 분모가
함께 작아지기 때문. 반대로 95kg·VO2peak 30 은 %VO₂ 가 1.39 까지 올라 산소가 훨씬 빨리 줍니다.
**한 변수만 보면 방향을 틀리고, 체인을 끝까지 따라가야 복귀 반경이 나옵니다.**

심박은 경사가 아니라 HRmax 가 가릅니다. 55kg 쪽이 186 에서 192 bpm 으로 오른 것은 몸이
더 힘들어서가 아니라 28세의 상한(220−28)이 더 높아 외삽이 덜 끊긴 결과.

**키는 받되 대사율에는 넣지 않습니다.** Pandolf 식에 키 항이 없습니다. 체중·하중·속도·경사·중력만
들어갑니다. `--height` 는 BMI 로 입력 조합이 타당한지 점검하고 출력 `_profile` 에 기록하는 데만 씁니다.
키를 모델에 넣으려면 체표면적 기반 열부하나 보폭 기반 속도 추정 같은 모델을 새로 붙여야 하고,
근거 문헌을 달지 않은 채 식을 만들지 않기로 했습니다.

### 프로필이 격자까지 간다 — "이 사람이 갈 수 있는 칸"

복귀 반경은 소모품 네 개(산소·냉각수·CO2·배터리)만 제약으로 봤습니다. 소모품은 수트가
정하는 값이라 사람이 바뀌어도 거의 그대로. **그래서 체력이 모자란 대원에게도 먼 칸을
열어 주고 있었습니다.** 사람 쪽 제약을 하나 더 넣었습니다.

```
유산소 한계  그 칸의 경사를 그 하중·속도로 걸을 때 %VO₂ > 1.0  →  거리와 무관하게 잠김
복귀 거리    소모품 기준 왕복 반경보다 멀면                   →  잠김
```

칸은 **두 제약을 모두 통과할 때만** 도달 가능합니다.

```bash
python scripts/personal_grid.py --mass 95 --age 45 --vo2peak 30
python scripts/personal_grid.py --compare     # 프로필 비교 표
python scripts/personal_grid.py --verify      # 검증·반대 방향 시험
```

하중 20kg · 속도 1.0 m/s · 목적지 작업 180분, 격자 3,067칸 기준.

| 프로필 | 평지 %VO₂ | 복귀 반경 | 도달 가능 칸 | 유산소로 잠김 |
|---|---|---|---|---|
| 기본 80kg · 34세 · VO2peak 37.5 | 0.41 | 4,311 m | **2,247칸 (73.3%)** | 50칸 |
| 55kg · 28세 · VO2peak 42 | 0.41 | 5,696 m | **3,023칸 (98.6%)** | 44칸 |
| 95kg · 45세 · VO2peak 30 | 0.50 | 3,746 m | **1,657칸 (54.0%)** | 117칸 |
| 기본, 지형계수 2.5 | 0.49 | 3,674 m | **1,582칸 (51.6%)** | 117칸 |

**같은 격자인데 사람에 따라 1,366칸(44.5%p) 차이가 납니다.** 체력이 낮은 쪽은 반경이
4,311 m 에서 3,746 m 로 줄고, 경사 때문에 못 걷는 칸이 50 에서 117 로 늘어납니다.
기본 프로필에서 유산소 한계가 걸리는 경사는 13.0° 이고, 도달 가능한 칸의 최대 경사도
12.9° 로 거기서 끊깁니다.

#### 거리 정의를 고친 기록

이 표의 거리는 **기지로부터의 거리**. 2026-12-06 에 고쳤습니다. 그 전에는 `rover_m` 을
읽고 있었는데, 그것은 **최근접 퍼서비어런스 웨이포인트까지의 거리**(S5 점수용)이고
기지 거리가 아닙니다. 기지 칸의 `rover_m` 조차 71 m. 두 값의 상관은 0.695 로 서로
다른 양. 반경 값은 그대로이고 **잠기는 칸 수가 늘었습니다**(작업 180분 40칸 → 782칸).
경로 적분을 평지 가정과 맞춰 보다 도달 칸 수만 어긋나서 찾았습니다.
[`docs/15_path_integral.md`](docs/15_path_integral.md) 에 적었습니다.

### 평지 가정을 버린다 — 경로 적분

위 반경은 **평지 보행 대사율**로 계산합니다. 칸별 경사는 유산소 판정에만 쓰고 경로를
따라 적분하지 않으므로 **반경은 낙관적인 값.** 오르막이 섞인 실제 경로는 같은
거리에서 소모품을 더 씁니다. `scripts/path_integral.py` 가 그 차이를 셉니다.

격자를 62×62(160 m) 정규 격자로 복원해 8방향 그래프를 만들고, 간선 비용을 **그 구간을
왕복하는 대사 에너지**로 두고 기지에서 Dijkstra 를 돌려 왕복 에너지가 최소인 경로를
얻습니다. 가는 길과 오는 길의 소모품 소비를 따로 누적합니다. 암석 피복은 저장소가 정한
규칙 `×(1 + 2·rock)`, 경사 25° 초과는 통행 차단.

![도달 가능 칸 비교](docs/figs/fig6_reach_compare.svg)

**그림 6. 평지 가정과 경로 적분.** 같은 프로필·같은 조건에서 거리 정의만 바꿨는데 도달 칸이
2,247칸에서 1,100칸으로 절반 아래가 됩니다. 잠그는 것은 대부분 소모품(1,586칸)이고 유산소
한계는 66칸. 경로가 아예 끊긴 칸은 0개 — 차단 규칙이 아니라 왕복 비용이 범위를 정합니다.
그래서 복귀 판단의 기준값은 평지 반경이 아니라 경로 적분 쪽으로 잡았습니다.

**경사에는 부호가 있습니다.** 칸마다 CTX DEM 20m 의 평균 고도 `elev_m` 을 넣었고
(`scripts/add_elevation.py`, 격자 **기복 231 m**), 구간 경사를 `(고도차 / 수평거리)` 로
부호 있게 씁니다. 가는 길이 오르막이면 오는 길은 내리막이고, 두 방향의 소모품 소비가
다릅니다. 한 구간의 왕복 비용 `E(+경사) + E(−경사)` 는 방향을 뒤집어도 같아서, 그 값을
간선 가중치로 두면 Dijkstra 가 왕복 최소 경로를 바로 줍니다.

내리막에는 바닥을 둡니다. Pandolf 원식은 경사 −20% 에서 −99 W 로 음수를 내는데, 걸어
내려가며 에너지를 만들 수는 없으므로 서 있을 때의 대사율(식의 첫 항 1.5·M, 80 kg 에서
120 W)을 바닥으로 썼습니다(`biomodel.metabolic_W`). 구간 경사의 99% 가 ±12.4% 안이라
바닥에 닿는 구간은 1% 안팎.

```bash
python scripts/path_integral.py --mass 95 --age 45 --vo2peak 30
python scripts/path_integral.py --compare     # 평지 가정과 비교
python scripts/path_integral.py --verify      # 검증·반대 방향 시험
```

| 프로필 | 평지 가정 | 경로 적분 | 차이 |
|---|---|---|---|
| 기본 80kg · 34세 · VO2peak 37.5 | 2,247칸 | **1,100칸** | −1,147칸 (−37.4%p) |
| 55kg · 28세 · VO2peak 42 | 3,023칸 | **1,958칸** | −1,065칸 (−34.7%p) |
| 95kg · 45세 · VO2peak 30 | 1,657칸 | **692칸** | −965칸 (−31.5%p) |
| 기본, 지형계수 2.5 | 1,582칸 | **721칸** | −861칸 (−28.1%p) |

**평지 가정은 도달 가능 칸을 2배 넘게 많이 셌습니다.** 그리고 경로 적분에서 프로필 간
격차가 더 벌어집니다: 1,958칸 대 692칸으로 **2.8배**이고, 평지 가정에서는 1.8배였습니다.
경사와 암석이 체력 차이를 증폭합니다.

기본 프로필에서 도달 불가 칸의 내역은 소모품으로만 1,586칸(전부 산소 제약), 유산소
한계로만 66칸, 둘 다 315칸. 경로가 끊겨 못 가는 칸은 0개. 도달 가능 칸의 경로
길이는 최대 3,543 m · 중앙값 2,224 m 이고, 지나는 최대 경사는 19.5°.

#### 설계 판단과 치우침 (명시)

- **경로는 에너지 최소로 고릅니다.** 제약 소모품은 사람·조건에 따라 바뀌므로 네 개를
  동시에 최소화하는 경로는 정의되지 않습니다. 물리적 동인인 대사 에너지를 목적함수로
  두고, 네 소모품은 그 경로 위에서 사후 평가합니다.
- **경사의 부호는 2026-12-06 에 넣었습니다.** 그 전에는 고도가 없어 왕복 양쪽에 같은 크기의
  경사를 물렸고, 그만큼 보수적으로 치우쳐 도달 칸을 721칸으로 셌습니다. 칸별 고도를 넣은
  뒤에는 1,100칸. 남은 치우침은 **칸 안의 잔주름** — 160 m 칸의 고도차로 구한
  경사는 중앙값 1.35° 인데 20 m 픽셀 기준 `slope_deg` 는 2.30°. 칸 안에서 오르내리는
  비용은 지형계수 η 가 일부만 흡수합니다.
- 격자의 경사는 최대 **22.7°** 라 25° 하드 차단은 한 번도 발동하지 않습니다. 암석도
  최대 0.32 라 간선비용 배수가 최대 ×1.64 이고 설계상의 ×3 까지 가지 않습니다. 지금
  도달 판정을 만드는 것은 **소모품 예산**.

### 점검

원본 데이터 없이 수 초에 끝납니다.

```bash
python scripts/profile_check.py              # 생체 체인
python scripts/personal_grid.py --verify     # 격자 연결 (6항목)
python scripts/path_integral.py --verify     # 경로 적분 (11항목)
python scripts/check_grid_numbers.py         # 위 숫자가 README 와 맞는지 (23항목)
python scripts/check_figs.py                 # 그림 안 숫자가 데이터와 맞는지 (58항목)
python scripts/check_figs.py --selftest      # 그 대조의 역방향 시험 (6가지)
python tests/test_biomodel.py                # 유닛 테스트 34개 (순수 함수)
python scripts/check_stdlib_only.py          # CI 단계가 의존성 없이 도는지
```

`profile_check.py` 는 두 가지를 봅니다. ① 인자를 주지 않은 기본 프로필이 커밋된
`data/synthetic_eva.json` 을 그대로 재현하는지(6스텝 전부 일치), ② 프로필을 바꿨을 때
대사율이 실제로 달라지는지.

`personal_grid.py --verify` 는 여섯 가지를 봅니다.

| | 확인 | 결과 |
|---|---|---|
| 1 | 기본 프로필이 `sortie_radius` 와 같은 반경·같은 거리 잠김을 내는가 | 4,311 m / 782칸 일치 |
| 2 | 유산소로 잠긴 칸이 모두 경사 임계 이상인가 | 임계 13.0°, 어긋난 칸 0개 |
| 3 | 체력을 낮추면 도달 칸이 줄어드는가 | 2,275 → 2,247 → 2,190 → 2,062 단조 감소 |
| 4 | 하중을 늘리면 도달 칸이 줄어드는가 | 2,731 → 2,247 → 1,807 → 1,404 단조 감소 |
| 5 | 프로필을 바꿨을 때 결과가 실제로 달라지는가 | 도달 칸 4가지·반경 4가지 |
| 6 | 키는 결과를 바꾸지 않는가 | 160cm·190cm 모두 2,747칸 |

`path_integral.py --verify` 는 여덟 가지를 봅니다.

| | 확인 | 결과 |
|---|---|---|
| 1 | 격자가 정규 격자로 복원되는가 | 62×62 = 3,844 자리에 3,067칸 |
| 2 | 경로 길이가 직선 거리보다 짧지 않은가 (삼각부등식) | 위반 0개 |
| 3 | 경로 적분이 평지 가정보다 적게 열어 주는가 | 1,100 ≤ 2,247 |
| 4 | 하중을 늘리면 도달 칸이 줄어드는가 | 1,383 → 1,100 → 836 → 544 단조 감소 |
| 5 | 작업 시간을 늘리면 도달 칸이 줄어드는가 | 2,686 → 1,769 → 1,100 → 226 단조 감소 |
| 6 | 경사 차단 칸을 도달 가능으로 세지 않는가 | 0개 |
| 7 | **반대 방향** — 암석 규칙을 끄면 도달 칸이 늘어나는가 | 2,048 ≥ 1,100 |
| 8 | **반대 방향** — 프로필을 바꾸면 결과가 달라지는가 | 4가지 값 |
| 9 | 경로를 따라 더한 고도차가 목적지와 기지의 고도차와 같은가 | 되짚은 439칸 · 어긋남 0 |
| 10 | **반대 방향** — 왕복이 고도 방향대로 비대칭인가 | 오르막 1.226 > 1 > 내리막 0.850 |
| 11 | 에너지 최소 경로가 산소로도 최소인가 | 3,066칸 전부 같음 · 초과 0.00% |

적분식이 닫힌식과 맞는지는 따로 확인했습니다. 경사·암석을 0 으로 강제하면 반경이
4,305 m 로 닫힌식 4,311 m 와 **비 0.999**. 남는 차이는 격자 이산화. 이 대조가
거리 정의 오류를 드러냈습니다.

**체중이나 체력을 바꿨는데 값이 그대로면 파라미터가 연결되지 않은 것이므로 FAIL 로 끝냅니다.**
단조성이 뒤집히는 경우도 FAIL — 방향이 틀린 모델은 숫자가 맞아도 쓸 수 없습니다.

## 한계

- 실제 환경 시험: 실제 수트 텔레메트리, 실제 대원, 화성 현장 조건에서는 시험하지 못했습니다. 지도 데모는 시나리오 시뮬레이션.
- 생체 모델: 지상 트레드밀 실측으로 보정한 심박식과 Pandolf 계산의 조합. 심박과 %VO₂ 관계가 화성 중력과 수트 착용 조건에서도 유지된다는 가정은 검증하지 못했습니다.
- 심박식 재현: PhysioNet 원본은 저장소에 담지 않았습니다(용량).
  - 2026-12-07 에 원본을 받아 `scripts/calibrate_hr.py` 를 다시 돌려 계수 70.5, 113.2 와 R²=0.77 이 같게 나오는 것을 확인했습니다.
  - 검사 992건 중 10샘플 이상인 981건을 쓰고 표본은 567,793개.
  - `data/synthetic_eva.json` 은 그 실행의 산출물이고, `scripts/repro_check.py --raw <원본 폴더>` 가 커밋된 파일과 바이트 단위로 대조합니다.
- S5(로버 근접) 투입 완료: Perseverance 웨이포인트 708개(sol 13\~2022)와의 최근접 거리로 환산했습니다.
  - 근접 근거가 없는 칸(>1km)은 0 으로 두어 분모에 포함하므로, 궤도 데이터만으로는 만점이 나오지 않습니다. 100점 칸이 99개에서 2개로 줄고 90점대가 23개에서 94개로 늘었습니다. 산출은 `scripts/add_s5.py`.
- S1 커버리지 81.1%: CRISM 미식별 칸 579개는 보간하지 않고 비워 둡니다.
- 데모 거리 축척: 1 틱은 3분이고 거리는 1/30 로 압축합니다. 실제 축척으로 계산하면 소모품 기준 복귀선이 8\~13 km 로 5 km 격자를 벗어나 게이트가 작동하지 않습니다. `?scale=real` 로 확인할 수 있고, 비교 수치는 `docs/14_troubleshooting.md` 2번 항목에 있습니다.
- 다중 소모품 복귀 한계는 구현했습니다(산소·냉각수·CO2·배터리 중 최소값). 피폭 고도 보정은 검토 후 적용하지 않았습니다(`docs/altitude_effect_check.md`).
- 데모의 SPE 처리: 활성 구간 동안 스텝마다 `spike_mSv` 를 더하는 단순화된 방식. 실제 선량률 곡선이 아닙니다.
- 데모의 산소 소모에는 `O2SCALE=0.80` 스케일이 걸려 있어 `synthetic_eva.json` 의 소모율과 수치가 다릅니다. 복귀선 계산에는 영향이 없습니다.
- `synthetic_eva.json` 의 `sustainable` 플래그는 %VO₂ 1.0 초과 여부. 체력 모델의 지속가능 임계 0.35 와 다른 기준이라 구분해서 읽어야 합니다.
- `data/spots.json` 의 score(92, 85, 78, 54)는 폴백용 추정치. 실제 표시 점수는 격자에서 읽습니다. 데모는 `spots.json` 을 불러오지 않고 같은 내용을 인라인으로 가지고 있습니다.
- 교신 음영은 DEM 시선 근사. 전파 회절과 중계 위성은 반영하지 않습니다. DONKI 이벤트 시각은 지구 기준.
- 경사 차단 25°, 안테나 높이 15m, 예비분 15%, 체력 임계 0.35, S2 재코딩표, 열관성 구간값은 모두 초기값.
- `data/layers.json` 은 레이어와 게이트의 설계 정의 파일. 데모와 스크립트는 이 파일을 읽지 않습니다.
- 데모의 Leaflet 은 CDN 에서 버전 고정 없이 불러옵니다. 오프라인에서는 지도와 배경 타일이 표시되지 않습니다.
- 키는 대사율 모델에 들어가지 않습니다. Pandolf 식에 키 항이 없어 `--height` 는 BMI 점검·기록용으로만 받습니다. 열부하·보폭을 넣으려면 모델을 새로 붙여야 합니다.

## 기술 스택

| 구분 | 사용 |
|---|---|
| 전처리 | Python, numpy, pandas, rasterio, pyogrio, shapely |
| 격자 형식 | GeoJSON (`grid.geojson`), JS 전역 (`grid.js`), GeoTIFF (`data/s2_jezero.tif`) |
| 데모 | 단일 HTML, Leaflet, OpenPlanetary 화성 배경 타일 |
| 경로 탐색 | A\* (이진힙, 데모 내 JavaScript 구현) |
| 외부 API 점검 | NASA DONKI, Mars 2020 raw images (`scripts/check_apis.py`, `scripts/fetch_pov.py`) |

## 폴더 구조

```
.
├── README.md
├── LICENSE
├── COMPLIANCE_CHECK.md          규정, 라이선스 점검 기록
├── MARSWALK_전체.md              기능별 데이터 검증 현황 종합 문서
├── marswalk_grid_demo.html      Leaflet 지도 데모
├── grid.js                      최종 격자 (window.GRID)
├── grid.geojson                 같은 격자의 GeoJSON
├── data/
├── scripts/
└── docs/
    └── figs/                    README 그림 6장 (SVG, make_figs.py 생성물)
```

### data/

| 파일 | 내용 |
|---|---|
| `synthetic_eva.json` | 보정 심박식으로 만든 EVA 6스텝(경사, 하중, %VO₂, 심박, 산소 소모) |
| `crew_spec.json` | 대원 제원. 체중 80kg, 나이 34, VO2peak 37.5, 심박식 계수, HRmax 186 |
| `consumables.json` | EVA 소모품 4종의 아폴로 PLSS 용량과 작업률별 지속시간 곡선 |
| `radiation.json` | 피폭 상수. RAD 0.64 mSv/day, 지형 차폐 최대 20%, SPE 스파이크, 고도 효과 |
| `weights.json` | 생명점수 지표, 순위, ROC/RS 가중치, 지표별 선정 근거와 출처 |
| `s2_jezero.tif` | SIM 3464 를 S2 0\~4 로 재코딩한 래스터. `build_grid.py --geo` 입력 |
| `layers.json` | 지도 레이어 정의(과학 레이어 5종, 안전 레이어) |
| `spots.json`, `spots.js` | 탐사 지점 4곳(좌표, POV 실사 URL, 메모, 사진 출처 메타 `img_meta`: sol·카메라·크레딧·RMC·촬영 좌표·스폿까지 거리). `.js` 는 전역판 |
| `pov_candidates.json` | Perseverance raw 이미지 후보 36건(sol, 카메라, 촬영 시각, URL, 크레딧, imageid, RMC, **촬영 좌표·고도**). RMC 로 웨이포인트와 매칭 |
| `m20_waypoints.json` | Perseverance 트래버스 웨이포인트 708개(sol 13\~2022, 위경도·고도·RMC). S5 레이어 입력 |
| `equipment.json` | 장비 무게(아폴로 문서값). 하중 L 입력용 |
| `donki_sample.json` | 우주기상 샘플 이벤트(NASA DONKI). 라이브 조회 실패 시 폴백 |
| `donki_recent.json` | `scripts/fetch_donki.py` 가 받은 최근 DONKI 알림. 데모가 우선 읽습니다. SEP·FLR 이 있으면 SPE 활성, CME 만 있으면 주의 표시 |

### scripts/

| 파일 | 내용 |
|---|---|
| `build_grid.py` | DEM 경사, 교신 + CRISM(S1) + 지질(S2) + THEMIS(rock) 을 격자로 산출 |
| `make_s2.py` | SIM 3464 지질 폴리곤을 유닛별 S2(0\~4) 래스터로 변환 |
| `calibrate_hr.py` | PhysioNet 실측으로 심박식 회귀 보정, 합성 EVA 시계열 생성 |
| `gen_biosignature.py` | 지표 순위에서 ROC/RS 가중치 계산 |
| `fetch_pov.py` | Perseverance raw 이미지(델타 POV) 수집 |
| `check_apis.py`, `check_datasets.py` | 외부 NASA API, 데이터셋 접근 점검 |
| `check_numbers.py` | README 가중치 표를 `data/weights.json` 과 ROC/RS 공식으로 대조 |
| `pipeline_selftest.py` | 위 두 검증 도구의 역방향 시험(일부러 어긋나게 바꿔 보고되는지 확인) |

### docs/

| 파일 | 내용 |
|---|---|
| [`1_model_spec_handoff.md`](docs/1_model_spec_handoff.md) | 모델 6종(대사율, 산소, 복귀선, 체력, 심박, 피폭)의 공식, 입출력, 상수 |
| [`2_sources.md`](docs/2_sources.md) | 상수값 출처 목록과 데이터셋 라이선스 |
| [`3_data_reference.md`](docs/3_data_reference.md) | 외부 NASA 데이터 6계열과 저장 패턴 |
| [`4_decision_log.md`](docs/4_decision_log.md) | 설계 결정 로그 |
| [`5_page_verification.md`](docs/5_page_verification.md) | 페이지별 요소, 데이터, 파일, 근거, 상태 목록 |
| [`6_raw_downloads.md`](docs/6_raw_downloads.md) | 원본 데이터 다운로드 링크 |
| [`7_biosignature_design.md`](docs/7_biosignature_design.md) | 생명점수 상세 설계 |
| [`8_grid_guide.md`](docs/8_grid_guide.md) | `build_grid.py` 격자 전처리 가이드 |
| [`9_verification_status.md`](docs/9_verification_status.md) | 생명점수 격자 검증 현황 |
| [`10_todo.md`](docs/10_todo.md) | 남은 작업 목록 |
| [`13_data_plan.md`](docs/13_data_plan.md) | 바로 수록 가능한 데이터 보강 기획 |
| [`14_troubleshooting.md`](docs/14_troubleshooting.md) | 만들면서 겪은 문제와 조치(증상·원인·확인·조치·남은 것) |
| [`altitude_effect_check.md`](docs/altitude_effect_check.md) | 피폭 고도 보정 검토와 적용 보류 근거 |
| [`suit_mass_impact.md`](docs/suit_mass_impact.md) | 수트 질량을 하중에 넣었을 때의 영향 분석 |
| [`11_hud_spec.md`](docs/11_hud_spec.md) | HUD 데이터 매핑 명세 |
| [`12_api_data_spec.md`](docs/12_api_data_spec.md) | 데이터, API 계약서. React + Leaflet 프론트 이식용 |

## 그림

여섯 장 모두 저장소 데이터에서 그린 생성물. 손으로 고치지 않고, 데이터가 바뀌면
다시 만듭니다. 외부 라이브러리 없이 SVG 를 직접 씁니다.

| 그림 | 보여 주는 것 | 입력 | 쓰이는 절 |
|---|---|---|---|
| [1 생명점수 격자](docs/figs/fig1_score_grid.svg) | 3,067칸의 점수 분포와 데모 핀 | `grid.geojson`, `data/spots.json` | 머리말 · [결과](#생명점수-격자) |
| [2 생체 모델 체인](docs/figs/fig3_biochain.svg) | 경사 → 대사율 → 산소 → 반경 | `scripts/biomodel.py`, `sortie_radius.py` | [배경](#배경) |
| [3 안전 레이어](docs/figs/fig2_safety_layers.svg) | 교신 음영 · 경사 · 암석 피복 | `grid.geojson` | [안전 레이어](#안전-레이어) |
| [4 심박 회귀](docs/figs/fig5_hr_regression.svg) | 회귀선과 HRmax 상한 | `data/crew_spec.json`, `synthetic_eva.json` | [심박식 보정](#심박식-보정) |
| [5 합성 EVA 시계열](docs/figs/fig4_eva_timeline.svg) | 6스텝의 심박·%VO₂ | `data/synthetic_eva.json` | [합성 EVA 시계열](#합성-eva-시계열) |
| [6 도달 가능 칸](docs/figs/fig6_reach_compare.svg) | 평지 가정 대 경로 적분 | `grid.geojson`, `scripts/path_integral.py` | [경로 적분](#평지-가정을-버립니다--경로-적분) |

```bash
python scripts/make_figs.py          # docs/figs/*.svg 다시 만들기
python scripts/make_figs.py --check  # 커밋본과 같은지만 확인
python scripts/check_figs.py         # 그림 숫자 58항목을 데이터로 재계산해 대조
```

그림 안의 수치는 README 본문과 같은 출처에서 나오지만 같은 글이 아니므로, 본문만 고치고
그림을 두면 어긋납니다. `check_figs.py` 가 그 어긋남을 잡고, `--selftest` 는 그 검사가
실제로 틀린 그림을 잡아내는지 반대 방향으로 시험합니다.

## 실행 방법

### 데모만 보기

원본 데이터가 필요 없습니다. `grid.js` 가 최종 산출물.

```bash
python -m http.server 8000
# 브라우저에서 http://localhost:8000/marswalk_grid_demo.html
```

`marswalk_grid_demo.html` 을 파일로 직접 열어도 지도는 동작하고, 이 경우 `data/donki_sample.json` 대신 인라인 기본값을 씁니다. Leaflet 과 배경 타일을 받기 위해 네트워크 연결이 필요합니다.

### 파이프라인 한 번에 실행

`scripts/run_pipeline.py` 가 네 단계의 입력·산출물 의존 관계를 선언하고 순서대로 실행합니다. 원본 데이터가 없는 단계는 받는 방법을 출력하고 건너뛰며, 산출물이 입력보다 최신이면 다시 만들지 않습니다.

```bash
python scripts/run_pipeline.py --check     # 단계별 상태만 출력
python scripts/run_pipeline.py --dry-run   # 실행 계획만 출력
python scripts/run_pipeline.py             # 실행 가능한 단계 전부 실행
python scripts/run_pipeline.py --only weights
python scripts/run_pipeline.py --verify    # 재실행 결과를 해시로 비교
```

### 검증과 그 검증의 역방향 시험

```bash
python scripts/check_numbers.py              # 가중치 숫자 29개 항목을 산출물·공식과 대조
python scripts/check_grid_numbers.py         # 격자·복귀·경로 숫자 23개 항목을 재계산과 대조
python scripts/check_grid_numbers.py --reverse   # 위 대조를 일부러 틀리게 해 잡히는지 확인
python tests/test_biomodel.py                # 유닛 테스트 34개
python tests/test_biomodel.py --reverse      # 식을 틀리게 바꿔 검사가 잡는지
python scripts/check_stdlib_only.py          # CI 9단계를 numpy·pandas 없이 실행
python scripts/check_stdlib_only.py --reverse    # 위 확인을 numpy 쓰는 스크립트로 시험
python scripts/pipeline_selftest.py          # 위 검증들을 일부러 어긋나게 해 보고되는지 확인
```

`check_numbers.py` 는 README 가중치 표 5줄(순위·ROC·RS), ROC(Barron 1992)·RS(Stillwell 1981) 공식 재계산, 가중치 합 1, README 가 쓰는 분모 0.714 를 `data/weights.json` 과 대조합니다. 네트워크 없이 돕니다.

`check_grid_numbers.py` 는 README 본문과 표 2개에 적힌 격자·복귀 반경·경로 적분 숫자
23개를 `grid.geojson` 과 모델 상수로 다시 계산해 대조합니다. `--reverse` 는 그 대조를
일부러 틀린 값으로 돌려 잡아내는지 확인합니다. 둘 다 원본 데이터 없이 돕니다.

`tests/test_biomodel.py` 는 **함수 단위** 검사. 나머지 검사는 파이프라인을 돌려 결과의
방향과 재실행 일치를 보기 때문에, 식 한 줄이 틀렸을 때 어느 함수가 틀렸는지 가리켜 주지
않습니다. 이 파일은 Pandolf 식을 **테스트 안에 따로 한 번 더 적어**(`ref_pandolf`) 구현과
맞추고, 손으로 계산한 값(80 kg·하중 20 kg·평지 = 120 + 12.5 + 300 = 432.5 W), 45° = 경사
100%, HRmax = 220 − 나이, 내리막 바닥 = 1.5·M 같은 기준점을 고정합니다. `--reverse` 는 식에
+1 W 를 더하거나 화성 중력을 1.0 으로 바꿔 검사가 실제로 FAIL 을 내는지 봅니다(4건 전부 탐지).

`check_stdlib_only.py` 는 CI 가 의존성을 설치하지 않는다는 조건을 검사로 남긴 것.
`numpy`·`pandas`·`scipy` 자리에 임포트하면 바로 실패하는 모듈을 놓고 `PYTHONPATH` 앞에
둔 뒤, 워크플로의 `run:` 명령을 읽어 그대로 실행합니다. 전이 의존까지 걸립니다. 단계가
늘어나면 검사 대상도 따라 늘어납니다. `--reverse` 는 `numpy` 를 쓰는 스크립트를 넣어
잡히는지 확인합니다.

`pipeline_selftest.py` 는 추적 파일 전부를 임시 폴더로 복사해 8가지로 어긋나게 바꾸고(README 표 수치, 분모, 산출물 값, 지표 순위 교환, 생성기 반올림 자리수, 선언한 산출물 경로, 건너뛰는 단계의 산출물, 산출물 삭제) 검증이 보고하는지 봅니다. 7가지가 보고되고, 남은 1가지는 근거를 적어 뒀습니다 - 원본 데이터(DEM, SIM 3464, PhysioNet)가 저장소에 없는 단계의 산출물(`grid.js`, `data/s2_jezero.tif`, `data/synthetic_eva.json`)은 재실행이 불가능하므로 해시 비교 대상이 아닙니다. 그 단계까지 덮으려면 원본을 받아 둔 환경에서 `--verify` 를 돌려야 합니다.

단계 순서는 `weights` → `hr` → `s2` → `grid` 이고, `grid` 는 `data/weights.json` 과 `data/s2_jezero.tif` 를 입력으로 받습니다. 선언한 산출물이 생성되지 않으면 실패로 처리하고 종료 코드 1 을 돌려줍니다.

`--verify` 는 실행 전후 산출물 해시를 비교해 같은 입력에서 같은 결과가 나오는지 확인합니다. 원본 데이터가 없는 환경에서 실행하면 `weights` 단계만 다시 돌고 `data/weights.json` 해시가 일치함을 확인할 수 있습니다.

### 격자 다시 만들기 (단계별 수동 실행)

의존성 설치 후 저장소 루트에서 실행합니다. 원본은 위 데이터 절의 경로에 둡니다.

```bash
pip install rasterio numpy pyogrio shapely pandas

# 1) 지질맵 → S2 래스터 (SIM 3464 원본 필요. data/s2_jezero.tif 가 이미 있으면 생략 가능)
python scripts/make_s2.py             # → data/s2_jezero.tif

# 2) 생명점수 격자 (S1 CRISM + S2 지질 + DEM 경사/교신 + rock 열관성)
python scripts/build_grid.py --dem jezero_dem.tif \
  --crism zenodo_5575824/jezeroFinal.tif \
  --geo data/s2_jezero.tif --geo-scored \
  --rock zenodo_4931348/Jezero_Thermal_Inertia_v1.tiff \
  --out grid.js --clip-km 5 --cell-px 8 --antenna-h 15

# 3) 심박식 보정 + 합성 EVA 시계열 (PhysioNet 원본을 ./physionet_data/ 에 받은 뒤)
python scripts/calibrate_hr.py        # → data/synthetic_eva.json, 계수와 R² 는 콘솔 출력

# 4) 생명점수 가중치 (어디서 실행해도 저장소의 data/weights.json 에 씀)
python scripts/gen_biosignature.py    # → data/weights.json
```

출력 `grid.js` 를 `marswalk_grid_demo.html` 옆에 두면 데모가 자동으로 읽습니다. 이번 정리에서는 원본 데이터가 없어 1\~3 단계를 다시 실행하지 못했고, 저장소에 있는 산출물만 대조했습니다. 4 단계는 다시 실행해 기존 `data/weights.json` 과 같은 결과가 나옴을 확인했습니다.

## 출처

지도, 과학

- S1 CRISM 광물맵: Parente, Itoh, Saranathan, Zenodo 5575824, https://doi.org/10.5281/zenodo.5575824 (CC-BY-4.0)
- S2 지질맵: Sun, V. Z. & Stack, K. M. (2020) USGS SIM 3464, https://doi.org/10.3133/sim3464
- 암석 피복: Edwards & Buz (2021) THEMIS Jezero TI, https://doi.org/10.5281/zenodo.4931348 (CC-BY-4.0)
- 보존 근거: Broz (2020) *Life* 10.3390/life10070113, iMOST (Des Marais 2018, NTRS 20180003291), Hickman-Lewis 2025 (Nat. Commun. 10.1038/s41467-025-57727-4)
- 가중치 공식: Barron & Barrett (1996) *Management Science* 42(11):1515-1523, Barron (1992) ROC, Stillwell (1981) RS

생체, 사람

- 심박 실측: Mongin D, García Romero J, Alvero Cruz JR (2021) "Treadmill maximal exercise tests from the Exercise Physiology and Human Performance Lab of the University of Malaga" (v1.0.1), PhysioNet, https://doi.org/10.13026/7ezk-j442, PhysioNet Contributor Review Health Data License 1.5.0.
  - 플랫폼 인용 Pollard TJ, et al. (2026) *Nature Health*
- 대사율: Pandolf (1977), NASA JSC EVA traverse 모델
- VO2peak, 지속가능 강도: NTRS 20220014309 (ISS 승무원), Coats 2003, W′BAL
- 소모품: 아폴로 15\~17 PLSS, EMU 지속시간과 작업률 NTRS 20150009506, 아폴로 12 텔레메트리 NTRS 19720019460
- 피폭: Hassler (2014) *Science* 10.1126/science.1244797 (Curiosity RAD), Guo (2026) *JGR Planets* 10.1029/2026JE009704 (지형 차폐)

## 라이선스

[MIT](LICENSE). 코드와 문서에 적용되며 외부 데이터셋은 각 원본 라이선스를 따릅니다.
