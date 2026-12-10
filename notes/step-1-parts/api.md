# 1단계 — 영역 api (외부 연동 API)

request.md "유지할 기능": 외부 연동 API: /api/v2/pages/ 응답의 항목 이름과 값이 그대로다.

## 1. 만든 파일
- `tests/test_api.py` — 테스트
- `tests/capture/api.py` — 골든 캡처 스크립트(요청 목록은 여기에만 있다)
- `tests/golden/api_pages_list.json`, `api_pages_filters.json`, `api_pages_detail.json`, `api_images.json`, `api_documents.json`, `api_errors.json`, `api_methods.json` — 단언하는 골든
- `tests/golden/api_info.json` — 단언하지 않는 참고 자료(raw 본문 키 순서, 응답 헤더)
- `notes/step-1-parts/api.md` — 이 문서

## 2. 테스트 개수와 결과
| 테스트 | 개수 | 내용 |
|:---|---:|:---|
| test_pages_list | 65 | 목록 기본값, limit/offset, 10개 타입별 type 필터, fields, order |
| test_pages_filters_and_search | 44 | search(+search_operator), slug/id/title/show_in_menus, child_of/descendant_of/ancestor_of, locale, translation_of |
| test_pages_detail | 42 | 페이지 30개 상세 전부 + 없는 id(1, 2, 0, 9999, -1, abc) + `?fields=` 등 |
| test_images | 64 | 이미지 목록(페이지네이션·order·search·tags·fields) + 이미지 37개 상세 전부 + 404 |
| test_documents | 11 | 문서 0개 목록, 없는 문서 404 |
| test_error_responses | 47 | 잘못된 파라미터의 400/404 JSON |
| test_methods_redirects_and_find | 27 | POST/PUT/DELETE 405, HEAD, 슬래시 없는 주소 301, `find/` 302/404 |
| test_pages_walk_agrees_with_detail, test_images_walk_agrees_with_detail | 2 | 목록을 끝까지 넘긴 결과 = 상세 응답, 누락·중복 없음, id 집합이 골든과 같음 |
| test_random_order_is_a_shuffle_of_the_same_items | 1 | `?order=random` 은 순서만 무작위 |
| 합계 | 303 | |

`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_api.py -q -p no:warnings` 3회 연속: 303 passed, 303 passed, 303 passed (각 약 6초). 건너뜀·xfail 없음. 골든 DB 불변 검사 통과.

## 3. 골든 위치와 캡처
- 위치 `tests/golden/api_*.json`. 각 파일 = `{"_env": {django 4.0.10, wagtail 2.16.3, python 3.10.22}, "cases": {"<METHOD> <URL>": {method, url, status, content_type, body | location | body_empty | body_checked:false}}}`.
- 캡처: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.api` (저장소 루트, legacy 환경). 두 번 연속 실행해 바이트 단위로 같은 결과가 나옴을 확인했다(결정적). 이후 재캡처 금지.
- 테스트는 골든에 적힌 method·url 을 그대로 다시 보내 비교한다. 테스트 코드에 기대값이 없다.

## 4. 각 테스트가 어떤 변경이면 실패하는가
- 목록/상세 골든 비교(test_pages_list 등): 응답의 어떤 키 추가·삭제·이름 변경, 값 변경(제목, slug, html_url, detail_url, first_published_at 형식, locale, show_in_menus, seo_title, alias_of, parent 구조), `meta.total_count`, 항목 수·순서(기본 정렬이 path 순에서 바뀜, order 의미 변경), limit 기본값·최대값(20) 변경, 오류 메시지 문구 변경, 상태 코드 변경, Content-Type 이 `application/json` 이 아니게 되는 것(charset 이 붙어도 실패), 날짜 형식 변경(`...Z`, 마이크로초 3자리).
- 이 사이트에 `api_fields` 가 하나도 없으므로 `?fields=*` 도 기본 필드(`show_in_menus`, `seo_title`, `search_description`, `alias_of` 와 이미지는 `width`/`height`)만 추가한다. 새 판에서 StreamField 나 모델 필드가 자동으로 새어 나오면(예: `body`) 실패한다.
- test_pages_filters_and_search: 검색 결과의 집합·순서(relevance), search_operator 의미, child_of/descendant_of 의 대상 집합이 바뀌면 실패.
- test_images: download_url(`/media/original_images/...` 상대 경로), width/height, tags 형식이 바뀌면 실패.
- test_error_responses / test_methods: 400 이던 것이 200/500 이 되거나, 405 본문이 `{"detail": ...}` 가 아니게 되거나, 301/302 의 Location 이 바뀌면 실패.
- test_*_walk_agrees_with_detail: 목록 페이지네이션이 항목을 빠뜨리거나 겹치게 하거나, 목록과 상세의 값이 어긋나면 실패. 페이지·이미지가 하나라도 늘거나 줄어도 실패(id 집합 비교).
- test_random_order: `order=random` 이 깨져 400 이 되거나 항목 값이 달라지면 실패.

## 5. 특이사항과 정규화
- **정규화 없음.** 응답을 파싱한 JSON 을 골든과 그대로 비교한다. 이미지 렌디션 URL·해시 같은 매번 달라지는 값이 응답에 없다(`download_url` 은 원본 경로, 이미지 API에 thumbnail 필드가 없다). `detail_url`/`html_url` 은 DB 의 Site(127.0.0.1:8000) 값이 그대로 나오며 골든에 `http://127.0.0.1:8000/...` 로 들어 있다.
- 비교는 파싱한 값 기준이라 키 순서는 보지 않는다. 항목 배열은 순서 그대로 비교한다. 참고로 캡처 시 raw 키 순서는 `api_info.json` 에 있다. 목록 최상위 `meta, items`; 항목 `id, meta, title`; 항목 meta `type, detail_url, html_url, slug, (fields=* 이면 show_in_menus, seo_title, search_description,) first_published_at, (alias_of,) locale`; 상세 meta 는 `type, detail_url, html_url, slug, show_in_menus, seo_title, search_description, first_published_at, alias_of, parent, locale`; 이미지 meta `type, detail_url, tags, download_url`. 본문은 들여쓰기 4칸 JSON.
- 본문이 Django 디버그 404 HTML 인 응답(`/api/v2/`, `/api/v2/pages/abc/`, `/api/v2/pages/-1/`)과 301/302 는 본문을 비교하지 않고 상태 코드(와 Location)만 고정했다(`body_checked: false`). DEBUG 설정에 따라 HTML 이 바뀌는 구현 세부이기 때문이다.
- 응답 헤더는 Content-Type 만 단언한다. `Allow: GET, HEAD, OPTIONS`, `Vary: Accept, Cookie` 등은 `api_info.json` 에 적기만 했다(새 판에서 DRF 버전에 따라 정당하게 달라질 수 있어 단언하지 않았다).
- 항목 순서가 동순위에 기댈 수 있는 곳을 피했다: `first_published_at` 은 페이지 3개(65, 78, 79)가 같은 값이라 `order=±first_published_at` 은 앞 2개(`limit=2`)만 고정했다. 이미지 `order=width` 도 동순위가 많아 넣지 않았다.
- **현재 사이트의 이상한 동작(고치지 않고 그대로 둠)**
  1. `?search=bread&search_operator=xx`(or/and 가 아닌 값)는 현재 **500 Internal Server Error**(Wagtail 이 ValueError 를 잡지 않음)다. 500 은 외부 계약으로 고정하기 부적절해 골든에서 뺐다(캡처 스크립트가 5xx 를 단언으로 막아 둠). 새 판에서 400 이 되든 500 이든 이 테스트는 상관하지 않는다.
  2. `?search_operator=or` 만 주고 `search` 가 없으면 무시되고 200(전체 목록)이다(api_errors.json 에 있음, 그대로 고정).
  3. `/api/v2/pages/` 에는 `tags` 필터가 없고(400), 이미지에는 있으나 DB 의 이미지에 태그가 하나도 없어 항상 빈 결과다. 태그가 있는 이미지의 응답은 고정하지 못했다.
  4. `?locale=fr` 은 404 JSON(`No Locale matches the given query.`)이다. 페이지는 언어 `en` 하나뿐이다.
  5. `/api/v2/pages/` 의 루트 페이지(id 1)와 id 2 는 404 이다. 사이트 루트(홈)는 id 60.
  6. `limit` 최대 20(`limit=21` 은 400). 전체 페이지 30, 이미지 37.
  7. 두 이미지 `?fields=` 에 썸네일/렌디션은 없고(`unknown fields: thumbnail`), 페이지에 StreamField(`body` 등)는 노출되지 않는다(`unknown fields: body`). "StreamField 직렬화 포함" 요구는 이 사이트에서는 해당 없음: 노출되는 StreamField 가 없다.

## 6. 못 한 것 · 사용자 결정이 필요한 것
- **위험 1: 검색 relevance 순서와 `total_count`.** `?search=` 계열(`api_pages_filters.json` 의 order 없는 search 항목)은 현재 판의 DB 검색 백엔드(SQLite FTS) 순위를 그대로 고정했다. Wagtail 8.1 에서 검색 백엔드·토크나이저가 바뀌면 순위나 집합이 정당하게 달라질 수 있다. 외부 연동이 순위를 쓰면 유지가 맞고, 아니라면 승급 전에 order 가 있는 항목만 남기도록 결정해야 한다(승급 중에는 수정 불가). 같은 검색을 `order=title`/`order=id` 로 고정한 항목도 함께 넣어 두었다.
- 태그 있는 이미지, 문서가 있는 경우, 비공개/초안 페이지(DB 에 live=False 페이지 0개)는 시드 데이터에 없어 고정하지 못했다.
- OPTIONS 응답(DRF 브라우저블 API 설명)은 단언하지 않았다.
- `?format=`·`Accept: text/html`(DRF 의 browsable renderer)은 시험하지 않았다.
- 인프라 문제는 발견하지 못했다. 새 패키지 설치 없음. 앱 코드 변경 없음, 변이 실험 하지 않음.
