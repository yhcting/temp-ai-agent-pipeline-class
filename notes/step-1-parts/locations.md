# 1단계 부분 기록 — locations (매장)

request.md "유지할 기능": 매장 — 영업시간과 영업 상태 문구가 보인다.

## 1. 만든 파일
- `tests/test_locations.py` — 테스트 24개
- `tests/_locations_extract.py` — 테스트와 캡처가 함께 쓰는 추출 함수 + 캡처할 시각을 고르는 함수 (캡처가 테스트 모듈을 import 하면 골든 부재로 실패해서 분리)
- `tests/capture/locations.py` — 골든 캡처
- `tests/golden/locations_pages.json` (시각과 무관한 목록·상세 정보), `tests/golden/locations_status.json` (시각별 영업 상태)
- 보조: `tests/_breads_extract.py`의 `check_image_served`를 그림 요청 확인에 재사용했다.

## 2. 테스트 개수와 결과
| 종류 | 개수 | 내용 |
|:---|:---|:---|
| 데이터 | 2 | DB 영업시간(요일·열고 닫는 시각·휴무)·좌표가 골든과 같다 / TIME_ZONE=UTC, USE_TZ=True |
| HTTP | 21 | 목록 1(제목순·주소·지도 링크·그림 alt/크기와 실제 요청), 상세 6(영업시간 글자·주소·소개·본문·지도 좌표·지도 script 주소·`<time datetime>`·breadcrumb), 히어로 그림 6(200+크기), 상태 문구 6(매장별 시각 52~56개), 상태 문구 글자·실시간 1, 404 1 |
| 브라우저 | 1 | Chromium(외부 요청 전부 차단)으로 상세를 열어 영업시간 목록과 상태 문구 하나가 보인다 |
`pytest tests/test_breads.py tests/test_locations.py` 3회 연속: 63 passed (24.6s / 24.6s / 24.4s). locations 단독 24 passed (약 20s).

## 3. 골든과 캡처
- 캡처: 저장소 루트에서 `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.locations`.
- `locations_pages.json`: env, 목록(항목 6, 제목순), 상세 6(영업시간 글자, `<time datetime>` 속성, 주소 줄, 소개, 본문 조각, 지도 위경도·마커 제목·script 주소(키는 `<GOOGLE_MAP_API_KEY>` 자리표시자, 테스트가 settings에서 채운다), 히어로 그림 실제 크기), DB 영업시간, 상태코드.
- `locations_status.json`: env, `time_model`(시각 모델 설명), `timezone_settings`, 상태 문구 두 개, 매장별 `[{instant, weekday, label, status}]` 328건.
- 영업 상태 문구 글자: 열림 `This location is currently open`, 닫힘 `Sorry, this location is currently closed`.

## 시각 모델 (코드를 읽고 파악한 입력 지점 — 값은 모두 실행으로 캡처)
- `LocationPage.is_open()`(bakerydemo/locations/models.py)은 `datetime.now()`(시간대 없는 현지 시각)로 요일 `now.strftime('%a').upper()`와 시각을 구하고, `hours_of_operation`에서 `day == 요일 AND opening_time <= 지금 AND closing_time >= 지금`인 행이 있으면 열림이다. 양 끝 포함(열 때 정각 열림, 닫을 때 정각까지 열림, 1초 지나면 닫힘). `closed` 플래그는 계산에 쓰이지 않는다(휴무일은 시각이 None이라 불일치로 닫힘이 된다). 템플릿은 `page.is_open`을 한 번만 호출한다.
- 시간대: `TIME_ZONE='UTC'`, `USE_TZ=True`이지만 `is_open`은 둘 다 쓰지 않고 호스트의 현지 시계(`datetime.now()`)를 쓴다. 호스트가 Linux면 Django가 `TZ=UTC`로 맞추지만 Windows에서는 맞추지 않는다 → 운영 환경에 따라 달라지는 값이다. 테스트는 `freezegun.freeze_time(instant)`(tz_offset=0)로 고정하므로 `now()`가 instant와 같다 = 시간대 표시 없는 벽시계 값이고 UTC로 읽어도 같다. 호스트 시간대와 무관하게 결정적이다.
- 영업시간 표시의 `<time datetime="MON: 08:00 - 18:00 UTC">`은 `settings.TIME_ZONE` 글자를 붙인 것이다(그 속성값을 골든에 고정). 화면 글자는 Django 로케일 시각 형식(`8 a.m.`, `6 p.m.`).

## 고른 시각과 문구가 바뀌는 경계
- 기준 주 2024-01-01(월) ~ 2024-01-07(일). 매장마다 요일별로 00:00:00 · 12:00:00 · 23:59:59, 영업하는 날은 여는 시각 -1초 / 정각, 닫는 시각 정각 / +1초.
- 추가: 일→월 자정 경계(2024-01-08T00:00:00), 같은 월요일 정오 다른 날짜·다른 해(2024-02-26, 2025-06-02), 윤일(2024-02-29 목), 해넘이(2024-12-31T23:59:59, 2025-01-01T00:00:00), 미국 서머타임 날(2024-03-10, 2024-11-03), 2026-12-10(목) 정오, 수요일 05:59:59/06:00:00.
- 예: Hof(`new-york`) 월 08:00:00 열림 ~ 18:00:00 열림(포함) → 18:00:01 닫힘, 수 08:00~20:00, 금 08:00~17:00, 화·목·토·일 항상 닫힘. 매장마다 두 상태가 모두 나타난다.

## 4. 각 테스트가 어떤 변경이면 실패하나
- `test_db_operating_hours_match_golden`: 영업시간 행·휴무·좌표 데이터가 마이그레이션/승급에서 바뀌거나 사라지면.
- `test_time_zone_settings_are_the_captured_ones`: TIME_ZONE/USE_TZ 설정이 바뀌면(영업 상태 골든의 전제가 깨짐).
- `test_index_lists_locations...`: 목록의 정렬(제목순)·누락·주소·지도 링크·그림 alt/크기/렌디션 실패가 바뀌면.
- `test_detail_shows_hours_address_body_and_map[slug]` (6): 영업시간 글자(요일, `8 a.m. - 6 p.m.`, `Closed`)나 `<time datetime>`이 바뀌거나(시각 형식 로케일 포함), 주소·소개·본문 조각·breadcrumb·지도 위경도·마커 제목·지도 script 주소(설정의 API 키 연결 포함)가 바뀌면.
- `test_detail_hero_image_...[slug]` (6): 히어로 렌디션이 생성되지 않거나 크기가 다르면.
- `test_status_phrase_matches_golden_at_every_captured_instant[slug]` (6): 요일 계산, 경계 포함/제외(`<=`/`>=`), 시각 비교, 휴무일 처리, 날짜·해 경계 처리가 바뀌면. 예를 들어 승급 중 `is_open`을 "버그 고치기"로 `TUE`/`THU`를 맞추면 화·목 항목이 전부 실패한다(현재 사이트는 화·목이 늘 닫힘).
- `test_status_phrases_are_the_golden_wording`: 두 문구의 글자가 바뀌거나, 둘 다/둘 다 아닌 상태가 되거나, 시각 미고정 실제 시각에서 오류가 나면.
- `test_unknown_location_urls`: URL 규칙이 바뀌면. 브라우저 테스트: 브라우저에서 영업시간/상태 문구가 안 보이면.

## 5. 현재 사이트의 특이사항
1. **버그처럼 보이는 것(고치지 않고 고정)**: `DAY_CHOICES`가 화요일 `TUES`, 목요일 `THUR`인데 `strftime('%a').upper()`는 `TUE`/`THU`라서 **화·목요일에는 영업시간이 8~20시로 적혀 있어도 항상 "currently closed"** 다. 골든에 그대로 들어 있다. 승급 후에도 이 동작이어야 테스트가 통과한다.
2. 매장 URL과 제목이 어긋난다: 제목 Hof → `/locations/new-york/`, Vik → `/london/`, Selfoss → `/wellington/`. 골든은 슬러그 기준.
3. 목록 `/locations/`에는 영업 상태나 영업시간이 **나오지 않는다**(제목·주소·Map 링크뿐). 요청서의 "목록에서 영업시간·상태" 캡처는 현재 사이트에 없는 내용이라 고정할 것이 없다(상세 6곳에서 고정).
4. 지도: `https://google.com/maps/?q=<lat_long>` 링크는 목록에 그대로 있고(Reykjavik은 쉼표 뒤 공백 포함 `64.144018, -21.950953`), 상세는 인라인 script에 위경도, 마커 제목, `https://maps.googleapis.com/maps/api/js?key=<설정의 키>&callback=initMap` 로 나온다. 외부 호출은 하지 않았다(Django 테스트 클라이언트는 원래 안 한다; 브라우저 테스트는 127.0.0.1 외 요청을 전부 차단하고 목록을 확인하며, 기대 외 외부 도메인이 있으면 실패한다).
5. 히어로 그림이 원본보다 작은 매장은 `fill-1920x600`으로 확대되지 않아 실제 크기가 다르다(예: Reykjavik 992x311). 골든의 `hero_fetched_size`로 고정.
6. 상세 본문 조각의 시작에 빈 `<p><br></p>`가 있다(공백만이라 조각에서 제외).
- 정규화: `tests.helpers.text`(공백 하나로) + 영업시간 글자에서 콜론 앞 공백 제거(`MON :` → `MON:`). 영업시간 글자는 "Opening hours"와 "Address" 사이의 main 텍스트.

## 6. 못 한 것 · 결정 필요
- 위 특이사항 1(화·목 항상 닫힘)을 목표 판에서도 유지할지: 현재 규칙은 "그대로 고정"이다. 사용자가 고치길 원하면 골든 갱신이 필요하므로 지금 결정해 두는 편이 좋다.
- 시각 고정은 `freezegun` 한 방식이다. 승급 때 `is_open`이 `timezone.now()`/`localtime()`으로 바뀌어도 TIME_ZONE=UTC라 같은 결과가 나오게 시각을 시간대 없는 UTC 값으로 적었다. 호스트 시간대가 UTC가 아닌 환경에서 `datetime.now()`를 그대로 쓰는 것을 따로 검증하지는 않았다(tz_offset을 쓰는 테스트는 만들지 않음 — 환경 의존 동작이라 고정 대상이 아니라고 판단).
- 앱 코드 변이 실험은 하지 않았다(지시).
