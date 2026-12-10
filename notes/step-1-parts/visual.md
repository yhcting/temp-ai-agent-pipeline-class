# 1단계 부분 보고 — 영역 visual

request.md 완료 조건 2 "화면이 원본과 같다".

## 1. 만든 파일
- `tests/test_visual.py`
- `tests/capture/visual.py` (실행: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -W ignore -m tests.capture.visual`; `VISUAL_OUT=<폴더>`를 주면 골든 대신 그 폴더에 PNG만 저장 — 안정성 실험용)
- `tests/golden/visual_screens.json` (화면 목록·뷰포트·PNG 크기·촬영 조건·환경·Chromium 판)
- `tests/golden/visual_screens/<화면>-<desktop|mobile>.png` 24장 (합계 약 25MB)

## 2. 테스트 수와 결과
| 종류 | 개수 |
|:---|:---|
| 브라우저: 실제 화면 vs 골든 스크린샷 (12화면 × 데스크톱 1280x800 / 모바일 375x800, 전체 페이지) | 24 |
| 데이터: 골든 PNG 완비·크기 일치 | 1 |
| 비교 함수 검증(가공한 골든으로, 앱 코드 무변경): 잡음 허용 4종×5화면 20 + 깨짐 검출 7종×5화면 35 + 모바일 ☰ 제거 1 | 56 |
| 합계 | 81 |
`pytest tests/test_visual.py -q -p no:warnings` 3회 연속 `81 passed`(약 37초). menu와 함께 `tests/test_menu.py tests/test_visual.py` 138 passed를 3회 연속 실행한 결과는 최종 보고 참고.

화면: 홈 `/`, `/blog/`, `/blog/wild-yeast/`, `/breads/`, `/breads/anadama-bread/`, `/locations/`, `/locations/reykjavik/`, `/gallery/`, `/about/`, `/contact-us/`, `/search/?q=bread`, 404(`/test404/`).

## 3. 촬영 조건과 안정성
- Chromium(Playwright, headless, 159.0.8154.6), deviceScaleFactor 1, locale en-US, reduced_motion, animations disabled, 폰트 로드·networkidle 대기. 서버는 `bakery_server`와 같은 방식의 별도 프로세스(골든 DB 복사본).
- 결정성을 위한 처리 2가지(캡처·테스트 동일):
  1. 127.0.0.1 이외의 요청은 차단(Google Maps 스크립트). 그래서 매장 화면의 지도 영역은 빈 칸이다.
  2. 매장 화면의 "This location is currently open / Sorry, this location is currently closed" 는 서버 시각(`datetime.now()`)에 따라 바뀌므로 응답 HTML에서 "currently open" 문구로 치환한다(문구 자체는 locations 영역이 지킴). 이것이 이 영역의 유일한 정규화다.
- 같은 판·같은 머신에서 24장을 3회 캡처해 화소 완전 일치(ImageChops.difference bbox = None)를 확인했다. 실제 테스트 촬영과 골든의 비교 결과도 다른 칸 0개다.
- 404는 `/test404/`(개발용 경로, 404.html을 상태 200으로 보여 줌)로 찍는다. DEBUG=True에서 진짜 404는 Django 기술 화면(Django 버전·URL 패턴 목록이 들어 있어 승급에서 달라지고 사이트 화면이 아님)이라 쓸 수 없다.

## 4. 허용 오차(compare)와 근거
규칙: ① 크기(너비x높이)가 정확히 같아야 한다. ② 8x8 칸 평균(PIL `reduce(8)`)의 채널별 차이가 16(/255)을 넘는 칸을 "다른 칸"으로 센다. ③ 다른 칸이 3개를 넘으면 실패.

왜 화소 비율이 아니라 칸 평균인가: 처음에 화소 단위(채널 차 > 24/48)를 시험했는데, JPEG 재인코딩만으로도 2% 화소가 넘어가는 반면 "메뉴 삭제"는 0.05~0.2%라 잡음이 신호보다 컸다(구분 불가). 칸 평균은 안티앨리어싱·썸네일 잡음을 지우고 구조 변화는 남긴다.

수치(5화면: about-desktop, home-desktop, bread-mobile, search-desktop, location-mobile 기준, 다른 칸 개수 / 최대 칸 차이):
- 허용해야 하는 잡음(모두 0개): JPEG q75 재인코딩 최대 차 10~14, 가우시안 블러 0.5px 최대 6~8, 0.5px 서브픽셀 이동 최대 14~16.
- 깨져야 하는 것(모두 실패): 본문 20px 밀림 3,430~27,192칸, 1px 옆 이동 161~1,411칸, 페이지 길이 +30px는 크기 불일치, 메뉴 지움 6~421칸(모바일 ☰ 영역만 지우면 6~19칸), 로고 지움 72~73칸, 글 한 줄 지움 67~283칸, 이미지 영역 지움 337~4,132칸, 모바일 홈 ☰ 단추만 지움 17칸(최대 차 146).
- 한계: 허용 한도 3칸은 잡음 흡수용 여유이다. 임계값을 20으로 올렸더니 location-mobile의 연한 회색 글 한 줄 삭제(최대 차 약 20)를 놓쳐 16으로 되돌렸다. 잡음 최대치(16)와 임계값(16)이 맞닿아 있으므로, 다른 판의 Chromium에서 글자 렌더링이 크게 달라지면 정상 화면이 실패할 수 있다(그때는 사람이 스크린샷을 보고 판단). 이미지 크기 같은 것은 칸 평균 아래의 변화(1~2px 정도의 색 번짐)는 못 잡는다.
- 크기를 정확히 요구하므로 1px의 레이아웃 변화(가로 스크롤 폭 포함)도 실패한다. 의도적이다.

## 5. 이 테스트가 어떤 변경이면 실패하는가
메뉴·로고·검색창·breadcrumb·푸터 사라짐 또는 위치 이동, ☰ 단추 사라짐/위치 변경, CSS(부트스트랩 교체 등)로 본문 폭·여백·폰트가 바뀌어 줄바꿈·높이가 달라짐, 이미지(히어로·썸네일)가 사라지거나 크기·자르기 변경, 페이지 길이 변경, 목록 순서·글자 변경으로 8x8 칸 평균이 크게 변하는 경우. 반면 Pillow 썸네일의 미세한 화소 차이, 글자 안티앨리어싱 차이는 통과한다.

## 6. 현재 사이트의 특이사항(고치지 않고 고정)
- 가로 넘침(전체 페이지 스크린샷 너비가 뷰포트보다 큼): 모바일 홈·갤러리 385px, 빵 목록 382px, 매장 상세 390px, 데스크톱 매장 상세 1295px(뷰포트 375/1280 기준). 골든이 이 너비를 포함하므로 승급 후에도 같은 넘침이 있어야 통과한다(넘침이 사라져도 실패한다 — 사용자 결정 필요 시 보고 대상).
- 매장 상세에서 지도 영역은 빈 칸(외부 요청 차단), 본문 아래에 큰 여백이 있다.
- 검색 결과 화면의 높이는 800(내용이 짧음).

## 7. 못 한 것·사용자 결정이 필요한 것
- 골든 PNG 24장 25MB가 git에 들어간다. 줄이려면 해상도/화면 수를 줄이거나 무손실 WebP로 바꿀 수 있다(결정 필요).
- 승급 환경(.venv312)의 Playwright가 다른 Chromium 판이면 글자 렌더링 차이가 생길 수 있다. `visual_screens.json`에 캡처 때 Chromium 판을 적어 두었다. 같은 판을 쓸 수 있으면 그게 가장 안전하다.
- 서버 시각 때문에 매장 영업 문구를 치환했으므로, 영업 문구가 화면에서 사라지는 회귀는 이 테스트가 아니라 locations 테스트가 잡는다.
- 변이 실험은 하지 않았다(메인 몫).
