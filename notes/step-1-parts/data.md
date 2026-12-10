# 1단계 영역 "data" (데이터) 기록

request.md: "데이터: DB의 페이지와 이미지가 그대로다"

## 1. 만든 파일
- `tests/test_data.py` (테스트 함수 11개, 파라미터화 포함 총 42개)
- `tests/capture/data.py` (캡처 스크립트), `tests/capture/data_dump.py` (DB를 JSON으로 옮기는 함수; 캡처와 테스트가 같이 씀. 승급 후에도 돌도록 `apps.get_model('wagtailcore', ...)` 만 쓴다)
- `tests/golden/data_counts.json`, `data_tree.json`, `data_images.json`, `data_pages.json`, `data_site.json`, `data_migrations.json`

## 2. 테스트 수와 결과
| 종류 | 개수 |
|:---|:---|
| 데이터(읽기 전용 DB 단언) | 42 (페이지별 필드 비교 31개 파라미터 포함) |

`pytest tests/test_contact.py tests/test_data.py tests/test_infra.py` 3회 연속 66 passed (data 42개 단독 약 0.5초). 골든 DB 해시 불변.

## 3. 골든과 캡처
`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.data` → `tests/golden/data_*.json` 6개. `golden/counts.json` 은 읽기만 한다(두 군데와 모두 비교: counts.json, 캡처).
- `data_counts.json`: 페이지·공개·이미지·문서·태그 수, 타입별 수
- `data_tree.json`: 트리 순서의 (treebeard path, depth, url_path, title, slug, live, 타입 클래스 이름)
- `data_images.json`: 이미지 37개 (id, 제목, file 경로, DB file_size, 너비, 높이, 태그, 컬렉션, 파일 존재 여부, 디스크 크기)
- `data_pages.json`: **31개 페이지 전부**의 제목·slug·url_path·live·메뉴 표시·SEO 제목/설명·locale, 타입별 필드(소개문, 이미지 제목, 원산지·빵 종류·재료, 매장 주소·좌표·영업시간 행, 블로그 부제·발행일·저자·태그, 홈 히어로/프로모/추천 섹션, 문의 폼 필드와 이메일 설정), StreamField 본문(블록 종류와 내용: 리치텍스트 원문, 제목·크기, 이미지 블록의 제목·캡션·출처, 인용구 등)
- `data_site.json`: Site(호스트·포트·기본 사이트·이름·루트 페이지), Locale, 컬렉션, 스니펫(People 4·FooterText 1·Country 25·BreadIngredient 5·BreadType 18), 태그 이름 13개, 시드 문의 제출 1건, 리다이렉트 0, 사용자(admin)
- `data_migrations.json`: 적용된 마이그레이션 이름(앱별). 참고용.

## 4. 각 테스트가 어떤 변경이면 실패하는가
- `test_counts_match_baseline_numbers` / `..._captured_golden`: 승급 중 페이지·이미지·문서·태그가 늘거나 줄거나, 타입별(블로그 6·빵 11·매장 6 …) 수가 달라지면(마이그레이션 중 데이터 유실, 콘텐츠 타입 이전 실패).
- `test_page_tree_matches_baseline_list` / `..._captured_golden`: 트리 순서·깊이·경로·제목·slug·공개 여부·타입이 바뀌면.
- `test_every_page_is_live_and_types_are_the_expected_classes`: 공개 상태가 풀리거나 모델 클래스가 달라지면.
- `test_images_list_matches_golden`: 이미지 제목·파일 경로·크기·너비·높이·태그·컬렉션이 바뀌거나 이미지가 사라지면.
- `test_image_files_exist_on_disk_with_same_size`: media 의 원본 파일이 없어지거나 바뀌면(이 테스트는 `bakerydemo/media/original_images` 가 채워져 있어야 한다).
- `test_page_fields_match_golden[<url_path>]`: 해당 페이지의 필드·StreamField 본문 블록·하위 행(영업시간·저자·태그·폼 필드)·M2M 이 하나라도 달라지면(StreamField JSON 마이그레이션에서 블록이 깨지거나 값이 바뀌는 경우 포함).
- `test_page_body_block_kinds_per_type_are_recorded`: 본문 블록 종류 목록이 바뀌면(위 테스트가 놓친 경우를 읽기 쉬운 형태로 이중 확인).
- `test_site_locale_and_collections`: Site 호스트/포트/기본 사이트, 로케일, 컬렉션이 바뀌면.
- `test_snippets_tags_form_submission_and_users`: 스니펫 내용·태그·시드 문의 제출·리다이렉트·관리자 계정이 바뀌면.
- `test_project_app_migration_history_is_preserved`: 프로젝트 앱(base·blog·breads·locations)의 기존 마이그레이션 적용 기록이 사라지면.

## 5. 특이사항·정규화·뺀 것
- **이미지 2개(Roberta Johnson, Olivia Ava)의 DB `file_size`가 디스크 파일 크기와 다르다** (예: 17829 vs 30099). 업스트림 시드의 불일치로 보이며 그대로 고정했다(DB 값과 디스크 값을 각각 고정).
- 이미지 파일 37개 모두 `bakerydemo/media/original_images/` 에 있다. 그 폴더에는 파일이 39개라 DB에 없는 파일이 2개 있다(고정하지 않음). `bakerydemo/media/` 는 git 무시 대상이고 `bakerydemo/base/fixtures/media`(추적됨)에서 복사된 것이므로, 새 환경에서는 `load_initial_data` 또는 복사가 먼저 필요하다.
- 사용자에게 보이는 이름이 같은 `str(...)` 표현을 쓴다: 이미지는 `image:<제목>`, 페이지는 `url_path`, 스니펫은 `str(obj)`. 날짜/시간은 ISO 문자열.
- 정규화 규칙(전부 `tests/capture/data_dump.py`): (1) 페이지는 `Page` 공통 필드를 뺀 모델 고유 필드만 값 비교(공통 필드 중 제목·slug·url_path·live·show_in_menus·seo_title·search_description·locale 은 따로 포함), (2) RichText 는 `.source`, (3) 관리자 댓글(`wagtail_admin_comments`) 하위 행은 제외 — 사용자에게 안 보이고 목표 판에서 바뀔 수 있음, (4) 하위 행은 sort_order, pk 순.
- **일부러 뺀 것**: ① 앱 라벨(`wagtailcore` 등)·콘텐츠 타입 이름 대신 타입은 파이썬 클래스 이름으로 비교(단, 타입별 수는 counts.json 키 형식 `app.model` 을 그대로 씀 — 이 라벨들은 목표 판에서도 `wagtailcore.page` 로 유지되는 것으로 알려져 있으나 확인하지 못했다. 만약 달라지면 counts.json 비교가 실패하므로 그때 보고할 것). ② 마이그레이션은 wagtail/django 앱 목록과 개수를 단언하지 않고, 프로젝트 앱의 기존 이름이 모두 남아 있는지(부분집합)만 본다. 승급에서 새 마이그레이션이 생기거나 앱 라벨이 `wagtail.core`→`wagtail` 로 바뀌어도 통과해야 하기 때문이다. ③ 페이지의 `first_published_at`/`last_published_at`/리비전/`translation_key`/ID 계열(내부값). 이미지 `id` 는 포함(사용자가 URL·API에서 보는 값).
- `data_pages.json` 은 약 60KB로 대표 몇 개가 아니라 31개 전부다(전체가 값싸고 더 강하다).
- 다음 승급 시 주의: 이 테스트는 `tests.settings_test` 가 복사한 **마이그레이션 전 골든 DB** 를 읽는다. 목표 판이 DB 스키마 변경(마이그레이션)을 요구하면, 2단계에서 복사본에 migrate 를 돌리는 방법이 필요한데 conftest/settings_test 는 지금 이를 하지 않는다. 메인이 결정해야 한다.

## 6. 못 한 것 · 사용자 결정
- 변이 실험은 하지 않았다. 변이 후보: 시드 페이지 하나의 `title`/본문 블록을 DB 복사본에서 바꾸기, 이미지 파일 하나 이름 바꾸기, `BreadPage.origin` 이 이전 중 비워지는 상황.
- 위 ①(app.model 키)과 마이그레이션 적용 방식은 2단계에서 실제로 바뀌는지 보고 필요하면 사용자가 결정.
