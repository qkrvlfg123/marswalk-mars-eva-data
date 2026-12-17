# MARSWALK 모델 근거와 출처 (2026-11-15)

> 생체, 대사, 방사선, 지형 모델에 쓴 값의 출처를 모은 문서.
> 값은 세 등급으로 나눕니다: 실측, 논문(공식이나 값), 추정(근거가 있고 교체 가능한 값).

---

## 0. 값의 종류

| 등급 | 뜻 | 예 |
|---|---|---|
| 실측 | 로버나 센서가 화성에서 직접 측정 | RAD 선량, 지형 피폭 차폐, 레골리스 물성 |
| 논문 | 발표된 방정식, 측정 평균 | Pandolf 식, VO₂peak, 지속가능 % |
| 추정 | 화성에서 직접 측정할 수 없어 논문 근거로 추정 | 지형계수 η, 산소통 용량 |

---

## 1. 대사율, Pandolf 방정식 (논문)

`M_W = 1.5·M + 2.0·(M+L)·(L/M)² + η·(M+L)·(1.5·v² + 0.35·v·G)`

- NASA JSC 가 EVA traverse 대사율 계산에 쓰는 식(Mars Campaign Office 지원, JSC Rock Yard 현장 측정). ntrs.nasa.gov/citations/20240001423
- 원 방정식: Pandolf, Givoni, Goldman (1977) J Appl Physiol 43(4):577-81
- 와트 → kcal: ×0.01433 kcal/(W·min). 산소 1L ≈ 5 kcal (20.9 kJ)
- 구현(`scripts/calibrate_hr.py`, 데모)은 경사 항에 화성 중력비 `g_mars=0.38` 을 곱합니다.

## 2. 생리 기준값 (논문)

| 값 | 쓴 값 | 출처 |
|---|---|---|
| VO₂peak | 37.5(남) / 42.1(여) ml/kg/min | ISS 승무원 평균, ntrs.nasa.gov/citations/20220014309 |
| 지속가능 작업률 | VO₂peak 의 30\~40% (35% 사용) | 같은 문헌 |
| 선발 평균 나이 | 34 → HRmax = 220 − 나이 | NASA 후보 평균, ntrs.nasa.gov/citations/20240001630 |
| 체중 | 80 kg | 추정. 대원 입력값(초기 문서 표기는 패드28), 데모 기본값 |
| 적재 하중 L (공구 + 시료통) | 20 kg 기본 (0\~50 범위) | 논문. Apollo 지질공구 총질량 22.9\~53.0 kg, Allton 1989 JSC-23454 |

적재 하중 L (`data/equipment.json`, 추정에서 논문 등급으로 올림)

Pandolf 식의 L 은 체중 외에 몸 밖으로 지거나 메는 하중(공구, 시료 수납통, 백팩/PLSS). 수트 착용 무게는 넣지 않습니다.

- 공구 캐리어 HTC 13.4 kg, 시료통 ALSRC(록박스, 빈 무게) 6.7 kg. Allton 1989, JSC-23454
- 임무별 지질공구 총질량(공구 + 용기): A11 22.9, A12 29.2, A14 34.1, A15 50.3, A16 53.0, A17 45.7 kg. 같은 카탈로그. 데모 기본 L 20 kg 은 Apollo 11 수준이고, 슬라이더 0\~50 은 A11\~A16 범위를 포함합니다.
- 참고 PLSS 질량: 제어부 포함 약 47 kg (104 lb), 본체 단독 약 38 kg (84 lb). NASA Apollo Lunar Surface Journal. PLSS 까지 L 에 넣는 고하중 시나리오용.

## 3. 지형계수 η (추정에서 논문 등급으로 올림, 레골리스 실측 근거)

쓴 값: η ≈ 2.0 (범위 1.8\~2.1)

- 화성 레골리스 실측은 느슨한 미세 모래에 해당합니다. Viking 밀도 1.0\~1.3 g/cc, 점착 0\~3.7 kPa (NTRS 20200003046). InSight 입자 0.06\~0.2 mm, 점착 0\~1 kPa (Delage 2017).
- 지형계수 표(Soule & Goldman 1972): 포장 1.0 부터 느슨한 모래 2.1 까지. 화성은 η 약 2.0 으로 둡니다.
- 리뷰: Richmond, Potter, Santee (2015)

## 4. 방사선 (대부분 실측)

| 값 | 쓴 값 | 출처 |
|---|---|---|
| 기준 선량 | 0.64 mSv/day | Curiosity RAD, Hassler 2014 Science |
| 지형 차폐 | 최대 약 19% 감소 | RAD 직접 관측, Guo 2026 JGR Planets |
| 고도, 대기 | 높을수록 증가 | RAD 4년 실측, Guo 2017 |

고도가 높을수록 피폭이 늘고 지형 차폐가 있으면 피폭이 줄어드는 방향은 둘 다 RAD 실측(차폐 최대 약 19\~24%). 데모는 차폐율 20% 를 씁니다.

## 5. 피로와 체력, W'BAL (critical power) (논문)

- 지속시간은 critical power 쌍곡선과 곡률상수 W' 로 설명됩니다. Coats 2003
- W'BAL: CP 초과 시 소모, 이하에서 회복, 고갈되면 탈진. 체력 모델이 이 구조를 따릅니다.

## 6. 교체 요약 (초기 데모값 → 근거값)

| 항목 | 기존 | 교체 | 근거 |
|---|---|---|---|
| η | 1.5 | 2.0 | 레골리스를 모래로 근사 |
| 피폭 차폐 | 60% | 약 20% | RAD 실측 (Guo 2026) |
| 피로 | 선형 | W'BAL | Coats 2003 |
| 적재 하중 L | 대표값 20 kg | Apollo 실측 22.9\~53.0 kg | Allton 1989 JSC-23454 |
| 암석 피복 rock | 없음 | THEMIS 열관성 실데이터 → 0\~1 | Edwards & Buz 2021 (Zenodo 4931348) |
| 심박식 | 70 + 116·%VO₂ | 70.5 + 113.2·%VO₂ | PhysioNet 실측 회귀 (§9) |

## 7. 요약

대사율은 NASA 가 쓰는 Pandolf 방정식, 생리값은 ISS 승무원 실측, 방사선 지형 차폐는 Curiosity RAD 직접 관측(최대 19%), 지형계수는 Viking 과 InSight 의 레골리스 물성, 피로는 W' 모델에 근거합니다. 직접 측정할 수 없는 값(η, 체중)만 논문 근거 추정이고 전부 교체할 수 있습니다.

---

## 8. 참고문헌 (제목과 링크)

대사율 (Pandolf)

- Pandolf KB, Givoni B, Goldman RF (1977) "Predicting energy expenditure with loads while standing or walking very slowly." J Appl Physiol 43(4):577-581. https://journals.physiology.org/doi/10.1152/jappl.1977.43.4.577
- NASA JSC Crew State & Risk Model (IEEE EMBC 2024). NTRS 20240001423. https://ntrs.nasa.gov/citations/20240001423

생리 기준값

- ISS 승무원 EVA 유산소 능력. NTRS 20220014309. https://ntrs.nasa.gov/citations/20220014309
- "EVA Metabolic Rate Model: Metabolic Rate Estimated from Heart Rate". NTRS 20210024317. https://ntrs.nasa.gov/citations/20210024317
- Apollo EVA 대사율 234 kcal/hr. NTRS 19910001262. https://ntrs.nasa.gov/citations/19910001262
- 우주인 demographics (나이 34). NTRS 20240001630. https://ntrs.nasa.gov/citations/20240001630
- 산소 1L ≈ 5 kcal. NTRS 20120003917. https://ntrs.nasa.gov/citations/20120003917

방사선

- Hassler DM et al. (2014) "Mars' Surface Radiation Environment Measured with the Mars Science Laboratory's Curiosity Rover." Science 343. https://www.science.org/doi/10.1126/science.1244797
- Guo J et al. (2026) "Influence of Mars Topography on Radiation Dose Detected by MSL." JGR Planets. https://doi.org/10.1029/2026JE009704
- Guo J et al. (2017) "Dependence of the Martian radiation environment on atmospheric depth." JGR Planets. https://arxiv.org/abs/1712.06987
- Khaksarighiri S et al. (2023) "Zenith-Angle Dependence of the Downward Radiation Dose Rate on the Martian Surface." JGR Planets. https://doi.org/10.1029/2022JE007644

지형계수 η, 레골리스

- Soule RG, Goldman RF (1972) "Terrain coefficients for energy cost prediction." J Appl Physiol 32(5):706-708. https://journals.physiology.org/doi/abs/10.1152/jappl.1972.32.5.706
- Richmond PW, Potter AW, Santee WR (2015) "Terrain Factors for Predicting Walking and Load Carriage Energy Costs: Review and Refinement." JSHP 3(3). https://jhp-ojs-tamucc.tdl.org/jhp/article/view/67
- Mars soil simulants 리뷰 (Viking 물성). NTRS 20200003046. https://ntrs.nasa.gov/citations/20200003046
- Delage P et al. (2017) "Mechanical Properties of Martian Regolith Simulants." Space Sci Rev. https://doi.org/10.1007/s11214-017-0339-7

적재 하중 L (공구, 시료통, PLSS)

- Allton JH (1989) "Catalog of Apollo Lunar Surface Geological Sampling Tools and Containers." NASA JSC-23454 (LESC-26676), Lyndon B. Johnson Space Center. https://www.lpi.usra.edu/captem/lsac/alltonLunarToolCatalog.pdf (HTC 13.4 kg, ALSRC 6.7 kg, 임무별 공구 총질량 22.9\~53.0 kg)
- NASA Apollo Lunar Surface Journal, Portable Life Support System (PLSS 제어부 포함 약 47 kg, 본체 약 38 kg). https://www.nasa.gov/wp-content/uploads/static/history/alsj/

생명점수 데이터셋 (S1 CRISM, S2 지질)

- S1 CRISM 광물맵: Parente M, Saranathan AM, Itoh Y, Tarnas JD, Seelos FP, Mustard JF, "Map of the dominant mineralogy over and around the Mars2020 landing ellipse with correspondent spectral signatures", Zenodo 5575824. https://doi.org/10.5281/zenodo.5575824 라이선스 CC-BY-4.0 (방법 논문: Itoh & Parente 2021, Saranathan & Parente 2021)
- S2 지질맵: Sun VZ & Stack KM (2020) "Geologic map of Jezero crater and the Nili Planum region, Mars", USGS SIM 3464. https://doi.org/10.3133/sim3464 라이선스: 미국 정부 저작물로 퍼블릭 도메인(출처 표기 권장)

암석 피복, 열관성 (rock 레이어, 안전과 A* 우회용)

- Edwards CS & Buz J (2021) "THEMIS-derived Thermal Inertia of Jezero Crater, Mars." Zenodo 4931348. https://doi.org/10.5281/zenodo.4931348 라이선스 CC-BY-4.0 (단위 J·m⁻²·K⁻¹·s⁻¹ᐟ², null=0)
- 기준값: 약 150 느슨한 모래, 350 굳은(indurated) 퇴적암, 1200 초과 결정질 화성암입니다. rock(0\~1) 은 2구간 선형 매핑(150→350 이 0→0.5, 350→1200 이 0.5→1.0).
- 해석 근거: Mellon et al. 2000 (TES 열관성), Fergason et al. 2006 (THEMIS TI), Edwards & Buz 2021 (Jezero TI 맵)

체력 (W′BAL, critical power)

- Coats EM et al. (2003) "Intensity-dependent tolerance to exercise after attaining V̇O₂max in humans." J Appl Physiol 95(2):483-490. https://journals.physiology.org/doi/10.1152/japplphysiol.01064.2002

생명점수 프레임워크

- iMOST, MSR SSTM, Sephton et al., Conrad & Eigenbrode, Hartz & George (2022, Frontiers), ExoMars Biosignature Score (EBS)

---

## 8-1. S5 로버 현장 근접 (실데이터)

| 항목 | 값 | 출처 |
|---|---|---|
| Perseverance 트래버스 웨이포인트 | 708개, sol 13\~2022, 위경도·고도·RMC | NASA MMGIS, `mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json` |
| S5 환산 기준 | ≤50m 4 / ≤150m 3 / ≤400m 2 / ≤1km 1 / 그 외 0 | 이 저장소 설계. 칸 한 변 160m 기준 |
| 지표 순위·가중치 | 순위 5, ROC 0.04 | `weights.json` (iMOST·Hartz & George 2022·CoLD scale 기반 순위) |

## 9. 심박 모델, PhysioNet 실측 보정

- 데이터: PhysioNet 트레드밀 최대운동검사. 검사 992건, 약 57만 샘플 (심박, VO2, 속도). 원본이 저장소에 없어 건수와 샘플 수는 기록값.
- 보정 결과: `HR = 70.5 + 113.2·%VO2` (R²=0.77)
- 비교: 보정 전 데모값(70 + 116·%VO2)과 계수 차이가 절편 0.5, 기울기 2.8. 데모는 보정식으로 교체했습니다.
- HRmax(220 − 나이 = 186)를 상한으로 두고, %VO2 가 1 을 넘으면 지속 불가 플래그를 붙입니다.
- 데이터셋: Mongin D, García Romero J, Alvero Cruz JR (2021) "Treadmill maximal exercise tests from the Exercise Physiology and Human Performance Lab of the University of Malaga" (v1.0.1), PhysioNet, DOI 10.13026/7ezk-j442. physionet.org/content/treadmill-exercise-cardioresp/
  - 라이선스: PhysioNet Contributor Review Health Data License 1.5.0 (재배포 시 라이선스 표기 필수)
  - 원 논문: Mongin et al. (2021) *Research in Sports Medicine*, DOI 10.1080/15438627.2021.1954513
  - 플랫폼 표준 인용: Pollard TJ, et al. (2026) "PhysioNet as a global platform for biomedical research." *Nature Health*.
- 산출물: `data/synthetic_eva.json` (실측 보정 기반 EVA 시계열), 스크립트 `scripts/calibrate_hr.py`

---

## 9-1. 수트 보행 대사율 — 검토했으나 적용하지 않은 문헌

검토 경위와 적용하지 않은 이유는 [`13_data_plan.md`](13_data_plan.md) A4.

- Norcross JR, et al. "Metabolic Costs and Biomechanics of Inclined Ambulation and Exploration Tasks in a Planetary Suit." NASA/TP-2010-216125, June 2010. NTRS 20110003409. MKIII 수트 경사 보행 예측식 `MR = b0 + b1·(V×G) + b2·L_shank + b3·L_shoulder + b4·P_suit + b5·M_suit`(MR 은 절대 VO2 L/min). 계수 수치는 보고서에 없습니다. 조건은 중력 0.12\~0.32 g, 속도 0.56\~0.97 m/s, 경사 0\~30%, 피험자 6명, pseudo R² 0.668, 잔차 ±0.30 L/min. 원문이 탐색적 결과이며 조건 밖 일반화를 금한다고 적고 있습니다.
- Norcross JR, et al. "Metabolic Costs and Biomechanics of Level Ambulation in a Planetary Suit." NASA/TP-2010-216115, 2010. 216125 의 참고문헌 2번으로 존재는 확인했으나 공개 다운로드가 되지 않아 식과 계수를 확인하지 못했습니다.
- Kim KJ, Hoffmann B, Estep P, Marshall-Goebel K, Buckland D. "Improving Metabolic Workload Estimation Accuracy for Planning and Analyzing Exploration Traverses." IEEE EMBC 2024. NTRS 20240001423. EVA 답사용 수정 Pandolf: `MF = (MP − CF) ⊛ DF`, `CF = η·[(G·(W+L)·V)/3.5 − ((W+L)·(G+6)²)/W + (25 − V²)]`, `DF = (1/D)·e^(−1/D)`. 측정 대 예측 회귀는 기존 방식 절편 234.82(SE 21.87)·기울기 0.50(0.01), 제안 방식 절편 201.80(16.00)·기울기 0.95(0.01). 피험자 4명, **수트 미착용**, 지구 1 g, JSC Rock Yard, 20분 이내 자율 속도의 예비 연구입니다. D 값과 지형 계수 η 의 선택 근거는 문서에 없습니다.
- Santee WR, Blanchard LA, Speckman KL, Gonzalez JA, Wallace RF. "Load carriage model development and testing with field data." US Army ARIEM, Natick, Tech Note TN03-3, June 2003. 위 CF 의 출처로 인용된 문서. 원문은 확보하지 못했습니다.

## 10. 데이터셋 라이선스와 저작자 표기 (재배포 시 준수)

외부 데이터 출처별 라이선스와 저작자 표기. Zenodo 두 건은 레코드의 `License` 필드를 확인했고(둘 다 CC-BY-4.0), PhysioNet 은 데이터셋 페이지의 라이선스를 따릅니다.

| 데이터셋 | 라이선스 | 저작자 표기 |
|---|---|---|
| CRISM 광물맵 (Zenodo 5575824) | CC-BY-4.0 | Parente, Saranathan, Itoh, Tarnas, Seelos, Mustard (2021) |
| THEMIS 열관성 (Zenodo 4931348) | CC-BY-4.0 | Edwards & Buz (2021) |
| USGS SIM 3464 지질맵 | 미국 정부 저작물, 퍼블릭 도메인 | Sun & Stack (2020), USGS (출처 표기 권장) |
| Jezero DEM, Mars Trek 타일 | NASA, USGS. 퍼블릭 도메인 | NASA/JPL-Caltech, USGS Astrogeology |
| MSL RAD 선량 (PDS) | NASA. 퍼블릭 도메인 | NASA/JPL, Hassler et al. (2014) |
| DONKI 우주기상 | NASA Open Data. 퍼블릭 도메인 | NASA/CCMC |
| Perseverance raw 이미지 | NASA. 퍼블릭 도메인 | NASA/JPL-Caltech/ASU |
| OpenPlanetary 베이스맵 | 공개 타일 서비스 (기저 데이터는 NASA/USGS 퍼블릭 도메인) | OpenPlanetary, NASA/USGS |
| PhysioNet 트레드밀 심박 | PhysioNet Contributor Review Health Data License 1.5.0 | Mongin, García Romero, Alvero Cruz (2021) |
| Leaflet (데모 지도 라이브러리) | BSD-2-Clause | Leaflet 기여자 |

준수 요약

- CC-BY-4.0 (CRISM, THEMIS): 재사용 시 저작자, 출처, 라이선스 링크(https://creativecommons.org/licenses/by/4.0/)를 표기하고 변경 여부를 밝힙니다.
- NASA/USGS 퍼블릭 도메인: 저작권 제한이 없습니다. 관례에 따라 "courtesy NASA/JPL-Caltech", "USGS" 로 출처를 표기합니다.
- PhysioNet (Contributor Review Health Data License 1.5.0): 데이터셋을 재배포할 때 라이선스 전문과 DOI 를 함께 둡니다. 표준 인용은 Pollard et al. (2026, *Nature Health*)와 데이터셋 저자(Mongin et al. 2021). 이 저장소에는 PhysioNet 원본이 들어 있지 않습니다.
- 이 저장소의 격자 산출물(`grid.geojson`, `grid.js`, `data/s2_jezero.tif`)은 위 소스를 가공한 2차 산출물. 배포할 때 원 소스의 라이선스(특히 CC-BY 저작자 표기)를 따릅니다.
