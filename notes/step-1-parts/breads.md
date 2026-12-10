# 1단계 부분 기록 — breads (빵)

request.md "유지할 기능": 빵마다 원산지와 종류가 보인다.

## 1. 만든 파일
- `tests/test_breads.py` — 테스트 39개
- `tests/_breads_extract.py` — 테스트와 캡처가 함께 쓰는 "화면에서 보이는 것 뽑기" 함수(목록 항목·상세·breadcrumb·그림 요청 확인). 맡은 목록에는 없지만, 캡처 스크립트가 테스트 모듈을 import 하면 골든이 아직 없어 실패해서 분리했다.
- `tests/capture/breads.py` — 골든 캡처
- `tests/golden/breads_table.json` — 골든

## 2. 테스트 개수와 결과
| 종류 | 개수 | 내용 |
|:---|:---|:---|
| 데이터 | 1 | 빵 11개의 (제목, 원산지, 종류)와 순서(`-first_published_at`)가 골든과 같다 |
| HTTP | 36 | 목록 1(순서·제목·링크·원산지·종류·그림 alt/크기), 상세 11(제목·소개·원산지·종류·재료·그림·breadcrumb·`<title>`), 목록-상세 일치 11, 목록 그림 11장 200+크기 1, 상세 그림 200+크기 11, 쿼리·페이지네이션 1, 404 1 |
| 브라우저 | 1 | Chromium으로 상세와 목록을 열어 원산지·종류 글자가 보이고 모든 `<img>`의 naturalWidth>0 |
`pytest tests/test_breads.py tests/test_locations.py` 3회 연속: 63 passed (24.6s / 24.6s / 24.4s). 단독 실행 39 passed.

## 3. 골든과 캡처
- `tests/golden/breads_table.json`: env(Django 4.0.10 / Wagtail 2.16.3 / Python 3.10.22), 목록(제목·intro·항목 11개), 행 11개 (title, 원산지, 종류, DB 값, 상세 정보 전부), 쿼리별 응답(`?page=2` 등 11종), 상태코드.
- 캡처: 저장소 루트에서 `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.breads` (실제로 `client`로 요청해서 만든다).
- (제목, 원산지, 종류):
  Bolani/Afghanistan/Flatbread · Black bread/Scandinavia/Rye bread · Bhakri/India Pakistan/Unleavened Flatbread · Bazin/Libya/Unleavened bread · Bammy/Jamaica/Flatbread · Baguette/France/Yeast bread · Bagel/Polish/Ashkenazi Jewish/Yeast bread · Arepa/South America (Northern)/Cornbread · Appam/India (Kerala) Sri Lanka/Varies widely · Anpan/Japan/Sweet bun · Anadama/United States (New England)/Yeast bread

## 4. 각 테스트가 어떤 변경이면 실패하나
- `test_db_bread_origin_and_type_match_golden`: Country/BreadType 값이나 FK가 바뀌거나 마이그레이션이 데이터를 잃으면, 빵이 사라지거나 `first_published_at`이 달라지면.
- `test_index_lists_every_bread_in_order_with_origin_and_type`: 목록의 정렬(최신 게시순)이 달라지거나, 항목 누락·중복, 원산지/종류 글자 누락, 링크 목적지(`pageurl`) 변화, 이미지 alt 또는 렌디션 크기(fill-180x180) 변화, `<title>` 변화.
- `test_detail_shows_origin_type_and_info[slug]` (11): 상세에서 Origin/Type/Ingredients 블록이 안 나오거나 값이 틀리거나, 소개글·그림 alt·크기(width-500)·breadcrumb 링크가 바뀌면.
- `test_list_item_and_detail_agree...` (11): 목록과 상세가 서로 다른 값을 보이면.
- `test_index_images_are_generated_and_served` / `test_detail_images_...` (1+11): `{% image %}` 태그가 없거나, 렌디션 URL이 404/비-이미지이거나, 실제 그림 크기가 태그의 width/height와 다르면(렌디션 생성 실패·이미지 라이브러리 오류).
- `test_index_pagination_and_unknown_query_parameters`: 한 쪽에 12개 미만일 때의 페이지 구성이 달라지거나(페이지네이션 nav 글자), `page`가 범위 밖·문자일 때 예외(500)나 빈 목록이 되면, 필터 쿼리가 갑자기 동작하면(현재는 무시).
- `test_unknown_bread_urls_are_404`: 사이트 루트·URL 규칙이 바뀌면(`/breads/`가 200, `/home/breads/`가 404).
- 브라우저 테스트: 그림이 브라우저에서 실제로 불러와지지 않거나 글자가 안 보이면.

## 5. 특이사항과 정규화 규칙
- URL은 `/breads/...`(Site 루트가 `/home/`이라 접두어가 없다). `/home/breads/`는 404.
- 원산지에 줄바꿈이 있는 빵이 둘이다(Bhakri `India\nPakistan`, Appam `India (Kerala)\nSri Lanka`). HTML에서는 줄바꿈이 공백으로 접혀 "India Pakistan"으로 보인다. 골든의 화면 값은 공백 정규화(`tests.helpers.text`) 결과, `db_origin`은 원본 그대로(줄바꿈 포함).
- 목록에는 원산지/종류 **필터가 없다**. `?origin=Japan`, `?type=Flatbread` 등은 무시되고 전체 11개가 나온다(골든에 그대로 고정).
- 페이지당 12개인데 빵이 11개라 한 쪽뿐: 페이지네이션 2쪽 이후의 링크 동작은 현재 데이터로는 확인할 수 없다. `page=2/0/-1/abc`는 모두 200이고 같은 11개(범위 밖은 마지막 쪽으로, 숫자 아님은 1쪽으로 처리).
- 버그처럼 보이는 것: 템플릿이 `breads.paginator.count > 1`(항목 수)로 페이지네이션 nav를 그려서, 한 쪽뿐이어도 "previous 1 (current) next" nav가 늘 나온다. 또 pagination.html의 쪽 링크가 `?page=&page=N` 꼴이다. 고치지 않고 nav 글자만 고정했다.
- 모든 빵의 `body`가 비어 있고 `ingredients`도 모두 비어 있다 → 재료 목록 렌더링은 현재 데이터로는 검증되지 않는다(재료 섹션이 안 나오는 것만 고정).
- 이미지 URL 파일명(`...fill-180x180-c100.jpg`, `..._STNnxpE.jpg`처럼 임의 접미사 포함)은 렌디션 규칙/저장소에 따라 달라지므로 고정하지 않았다. 대신 요청해서 200·image/*·태그 크기와 실제 크기 일치를 본다.
- 정규화: 모든 글자는 `tests.helpers.text`(공백 하나로). 그림 비교에서는 `src`를 제외한다. 상세 페이지의 그림 태그는 반응형 때문에 2개(같은 그림)다.

## 6. 못 한 것 · 결정 필요
- 이미지 렌디션: 골든 DB에는 렌디션 행이 51개 있는데, 목록용(fill-180x180) 등은 이미 들어 있고(파일은 media에 있어야 200이 된다), 상세용 `width-500`과 매장 히어로 `fill-1920x600`은 DB에 없어서 **테스트마다 처음 렌더링할 때 새로 만들어진다**(확인: 빈 복사본에서 상세 요청 1회당 Rendition 행 +1). 그 행은 롤백되지만 파일은 media에 남아 `..._STNnxpE.jpg` 같은 접미사 파일이 계속 쌓인다(현재 media/images에 1600여 개). 목록용 렌디션 파일을 media에서 지우면 목록 그림 테스트가 404로 실패한다 = 의도한 감지. 새 환경(media 비어 있음)에서는 목록 그림이 먼저 깨진다는 점을 메인이 알아야 한다.
- 앱 코드 변이 실험은 하지 않았다(지시).
