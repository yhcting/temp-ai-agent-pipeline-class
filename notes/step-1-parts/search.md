# 1단계 부분 보고 — 검색 (search)

## 1. 만든 파일
- `tests/test_search.py`, `tests/capture/search.py`, `tests/golden/search_queries.json`

## 2. 테스트 수와 결과 (legacy `.venv`)
| 종류 | 개수 | 내용 |
|:---|--:|:---|
| 데이터 | 2 | 골든 캡처 자체 점검(세 종류가 모두 잡히는가, 섞임 쿼리가 진짜 섞이는가) — 골든 파일만 읽음 |
| HTTP | 40 | 종류별 5, 섞임 8, 대소문자 4+1, 결과 없음 4, 빈 쿼리 3, 이상 입력 6, 쪽 번호 6, 결과 링크 따라가기 2, 헤더 폼 제출 1 |
| 브라우저 | 1 | Chromium 1280px 헤더 검색창에 bagel 입력+Enter |
`pytest tests/test_search.py` 43 passed, 3회 연속 통과(8~9초). blog와 합쳐 81 passed x 3.

## 3. 골든과 캡처
`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.search` -> `tests/golden/search_queries.json`(env 포함). 쿼리 목록은 캡처 스크립트 상단 `QUERIES`. 각 항목: 상태, `<title>`, h1, 안내 문구가 든 본문 글자, 결과(종류 표시 'Blog post:'/'Bread'/'Location:', 제목, href, 항목 글자), 쪽 나눔 유무. 또 `page_param`(page=1,2,999,0,-1,abc), 홈 헤더 폼(`form`)과 그 폼 제출 결과(`form_click`).

## 4. 각 테스트가 어떤 변경이면 실패하나
- 종류별/섞임/대소문자/이상 입력 파라미터화 테스트: 검색 대상에서 글·빵·매장 중 하나를 뺌(뷰의 BlogPage/BreadPage/LocationPage 목록), SearchField 변경(본문·주소 검색 안 됨), 검색 인덱스 손실 또는 백엔드 교체, 결과 순서(트리 순) 변경, 종류 표시 문구('Blog post:' 등) 변경, 링크 목적지 변경, 안내 문구 변경, 대소문자 구분 도입, 악센트 접기(hofn=Höfn) 변화.
- `test_each_page_type_is_found_by_some_query`, `test_mixed_queries_really_mix_types`: 캡처가 세 종류를 못 담았을 때(캡처 오염)만 실패 — 골든 자체 점검.
- `test_case_variants_give_same_results_as_lowercase`: 대소문자에 따라 결과가 달라짐.
- 결과 없음 3종: 결과 없는 쿼리가 오류가 나거나 다른 문구/결과를 냄. 빈 쿼리: `q=` 빈 값/파라미터 없음/`query=`(다른 이름)이 검색으로 취급되거나 오류가 남.
- `test_page_parameter_never_leaves_results`: 잘못된 page 값이 404/오류/빈 화면이 됨.
- `test_result_links_lead_to_pages_with_that_title`: 결과 링크가 깨지거나 다른 페이지로 감.
- `test_header_search_form_submits_to_search_results`: 헤더 폼의 action/입력 이름 변경(예: q -> query), `/search` -> `/search/` 301 이동 변경.
- 브라우저 테스트: 검색창이 데스크톱 폭에서 안 보이거나 Enter 제출이 안 됨, JS가 폼을 가로챔(jQuery 교체 시 회귀 포착).

## 5. 특이사항·정규화
1. **파라미터 이름은 `q`**. 안 쓰는 템플릿 `search/search_box.html` 은 `name="query"` 라서 요청한 `?query=` 로 검색하면 "You didn’t search for anything!" 가 나온다(캡처·고정함). 헤더 검색창(`includes/header.html`)은 `q`.
2. **공백뿐인 쿼리(`q=%20%20`)는 현재 500**(wagtail DB 백엔드 `AttributeError: 'NoneType' object has no attribute 'as_sql'`). 버그라 고정하지 않았다(테스트 없음). 승급 후 200 이 되면 정당한 개선이다. 사용자 결정 필요시 메인이 판단.
3. 결과 순서는 **관련도가 아니라 페이지 트리 순**이다(뷰가 id 목록으로 `Page.objects.filter(id__in=...)` 를 다시 조회하므로 treebeard path 순: 빵 -> 매장 -> 블로그). 동순위 불안정이 없어 순서까지 단언한다. 승급 중 Page 기본 정렬이 바뀌면 실패한다.
4. 검색 대상은 제목·본문(+매장 주소)뿐. 빵 원산지·종류('Mexico')나 슬러그('london')로는 안 나온다(매장 'Vik'의 slug가 london, 'Hof'의 slug가 new-york 인 것은 시드 데이터 특성). 'pie', 'cake', 'cream', 'iceland' 는 매장 6개 전부에 걸린다(시드 본문이 같음).
5. 결과 종류 표시: 글 'Blog post:', 매장 'Location:', 빵은 콜론 없는 'Bread'(템플릿 else 가지). 그대로 고정.
6. 다단어 쿼리는 AND(`bread soda` -> 3건). 악센트 접기(`hofn` -> Höfn), 따옴표·`*` 는 무시되고 단어 검색됨. 이 묶음은 `engine_sensitive`로 따로 둬서 검색 엔진 구현 차이에 가장 민감하다는 표시를 했다.
7. 검색 인덱스는 골든 DB에 이미 채워져 있었다(wagtailsearch_indexentry 72행; 글·빵·매장 포함). 재생성하지 않았다. DB 검색 백엔드(`wagtail.search.backends.database`) 확인함.
8. **쪽 나눔은 도달 불가**: 한 페이지 10개인데, 시드 단어 약 869개를 전수 검색해 보니 한 쿼리의 최대 결과가 8건이었다. 그래서 큰 page 값은 항상 첫(유일한) 쪽으로 돌아간다만 고정(`page_param`). 진짜 다음 쪽 화면은 캡처 불가.
9. 검색은 `Query.add_hit()` 으로 DB에 쓴다(복사본, 롤백됨). 골든 DB 불변 검사 통과.
- 정규화: 항목·본문 글자는 `compact`(모든 공백 제거)로 비교, 제목·링크·종류 표시는 그대로 비교. 시각·ID 값은 쓰지 않는다.
- 셀렉터: `.col-md-8 ul > li`, `li h4 a`, `form.search`, `input[name=q]` — 우리 템플릿 구조에 묶임.

## 6. 못 한 것·결정 필요
- 공백뿐인 쿼리 500(위 5-2): 승급 후 동작을 사용자가 정해야 함(고정하지 않음).
- 쪽 나눔 실화면 캡처 불가(위 5-8).
- 좁은 화면(375px)에서는 헤더 검색 입력이 숨겨져 있어(`is_visible` False) 브라우저 검색 테스트는 데스크톱 폭만 다뤘다.

## 7. 변이 확인 (임시 복사본에서 수행, 작업 트리는 건드리지 않음)
12건 모두 실패(KILLED): 매장/빵/글 각각 검색 대상에서 제외, 파라미터 이름 q->query, 결과 순서 반전, 대소문자 처리 변경, 종류 표시 문구 변경, 결과 링크를 '/'로 변경, 결과 없음 문구 변경, 빈 쿼리 문구 변경, 헤더 입력 이름 변경, 쪽 크기 10->3. 생존한 변이 없음.
