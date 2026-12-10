# 1단계 부분 보고 — 블로그 (blog)

## 1. 만든 파일
- `tests/test_blog.py`, `tests/capture/blog.py`
- `tests/golden/blog_index.json`, `blog_tags.json`, `blog_posts.json`

## 2. 테스트 수와 결과 (legacy `.venv`, Wagtail 2.16.3 / Django 4.0.10 / Py 3.10.22)
| 종류 | 개수 | 내용 |
|:---|--:|:---|
| 데이터 | 1 | DB 태그 13개가 골든 태그 목록과 같다 |
| HTTP | 37 | 목록 4, 태그 쪽 13(태그마다), 태그-상세 일치 2, 이상한 주소 5, 태그 누르기 1+6(목록, 글 상세마다), 글 상세 6 |
| 브라우저 | 0 | (태그 누르기는 링크 href 따라가기로 재현, 브라우저 불필요) |
`pytest tests/test_blog.py` 38 passed, 3회 연속 통과(9~10초). 두 파일 합쳐서도 81 passed x 3.

## 3. 골든과 캡처
`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.blog` (저장소 루트). 환경 정보(`env`)가 각 JSON에 있다.
- `blog_index.json`: /blog/ 제목·h1·글 카드(제목, href, 요약, 날짜+글쓴이 줄; 화면 순서)·태그 링크(글자, href)·쪽 나눔 없음.
- `blog_tags.json`: DB의 모든 태그 13개(글에 안 붙은 5개 포함)별 `/blog/tags/<slug>/` 결과(상태, 글 카드 순서, "Viewing all blog posts by", 빈 안내 문구, h1, 태그 목록), 이상한 주소 5개(`odd_paths`), 목록·상세에 나온 태그 href를 실제로 따라간 결과(`click_results`).
- `blog_posts.json`: 글 6개 상세(제목 태그, h1, 소개, 글쓴이, 날짜, 태그 단추 글자·href, 소제목, 본문 전체 글자, 이동 경로(breadcrumb)).

## 4. 각 테스트가 어떤 변경이면 실패하나
- `test_index_lists_posts_in_same_order`: 목록 정렬(-date_published) 변경, 글 누락/추가, 링크 목적지 변경.
- `test_index_cards_show_summary_date_and_authors`: 요약 단어 수(truncatewords 15), 날짜 표기, 글쓴이 목록·순서 변경.
- `test_index_heading_and_no_pagination`: 제목/h1 변경, 쪽 나눔 도입, 안내 메시지가 새로 끼어듦.
- `test_index_lists_tag_links`: 태그 목록의 글자·href·정렬(알파벳순) 변경, 태그 누락.
- `test_golden_tag_set_matches_database`: 태그 데이터 변경(마이그레이션 중 손실).
- `test_tag_page_shows_only_that_tags_posts[태그 13개]`: 태그 필터가 다른 글을 섞거나 글을 빼거나 순서(트리 순)를 바꿈, 안내 문구·h1 변화, 글 없는 태그의 빈 화면 안내 변화.
- `test_tag_pages_agree_with_post_detail_tags`: 필터와 글 상세의 태그 표시가 서로 어긋남(한쪽만 고장).
- `test_tag_pages_cover_every_index_post`: 태그 쪽에 목록에 없는 글이 나오거나, 어떤 글도 태그 쪽에 안 나옴.
- `test_unusual_tag_urls_behave_as_before[5]`: 없는 태그·대문자 태그의 안내 메시지와 /blog/ 이동, `/blog/tags/` 이동, 슬래시 없는 주소의 301, 잘못된 슬러그 404 변화.
- `test_clicking_tag_links_on_index_filters_posts`: 목록의 태그 링크 href가 잘못되거나(경로 규칙 변경) 눌러서 얻는 글 집합이 달라짐.
- `test_clicking_tag_links_on_post_page_filters_posts[글 6개]`: 상세의 태그 단추 href가 깨지거나 눌러서 나오는 목록에 그 글이 없음.
- `test_post_page_shows_title_authors_date_tags_body[글 6개]`: 상세의 제목·소개·글쓴이·날짜·태그·소제목·본문 글자·breadcrumb 변화(StreamField 렌더링 손상, 이미지/글 블록 글자 누락 포함).

## 5. 특이사항(고치지 않고 그대로 고정함)와 정규화
1. **태그 쪽의 글 순서는 목록과 다르다.** `/blog/` 는 `-date_published` 순이지만 `tag_archive` 는 `get_posts()`(정렬 없음)이라 페이지 트리(path) 순이다(예: yeast 태그: Tracking Wild Yeast, Bread and Circuses, The Joy of (Baking) Soda). 골든은 이 순서를 고정한다.
2. **태그 쪽 화면은 `page` 컨텍스트 없이 렌더**된다: `<title>` 이 'Wagtail demo bakery' 뿐이고 h1·소개가 없고 위쪽 태그 목록도 없다(`render(request, 'blog/blog_index_page.html', {tag, posts})`). 버그처럼 보이지만 고정했다. 승급 중 렌더 방식이 바뀌어 h1이 생기면 `test_tag_page_shows_only_that_tags_posts` 가 실패한다 — 정당한 변경이면 사용자 판단 필요.
3. 태그 링크 href 는 끝 슬래시가 없다(`/blog/tags/yeast`), 눌러서 301 -> `/blog/tags/yeast/`.
4. 없는 태그 / 대문자 `Yeast`(태그 slug는 소문자) -> 302 `/blog/` + 안내 메시지 `There are no blog posts tagged with "..."`. `/blog/tags/` -> 302 `/blog/`(메시지 없음). 공백 포함 슬러그 -> 404. 글에 안 붙은 태그 5개(pineapple, bike, economics, europe, pie)는 200 + "Oh, snap" 빈 화면.
5. DB 태그 13개 중 `/blog/` 태그 목록에 나오는 것은 8개(글에 붙은 것만).
6. 날짜는 `Jan. 12, 2019` 형식(Django 'en' 로케일 기본 형식). 승급으로 형식이 바뀌면 실패한다(사용자에게 보이는 값이라 의도적으로 고정).
- 정규화 규칙: 글 상세 본문 비교(`compact`)는 **공백을 모두 지운 문자열**끼리 비교한다(줄바꿈·띄어쓰기 위치만 다른 마크업 변화를 허용). 그 외에는 `text()`가 공백을 하나로 정리한 것을 그대로 비교한다. 시각·ID 등 환경 값은 쓰지 않는다. 이상한 주소 테스트는 안내 메시지가 쿠키로 쌓이므로 한 번만 요청한다(캡처도 새 클라이언트로 요청).
- 셀렉터는 이 저장소 템플릿의 클래스(`.blog-list-item`, `ul.blog-tags`, `a.btn-sm`, `.blog-meta`, `.outline`, `ul.messages`)를 쓴다. 템플릿을 승급하며 클래스를 바꾸면 테스트가 깨질 수 있다(앱 템플릿은 우리 소유라 보통 안 바뀜).

## 6. 못 한 것·결정 필요
- 없음(블로그는 쪽 나눔이 없어 쪽별 캡처 불필요). 위 5-2(태그 쪽 h1/제목 없음)를 승급 때 "고쳐지면 실패해도 되는가"는 사용자 결정 사항.

## 7. 변이 확인 (임시 복사본에서 수행, 작업 트리는 건드리지 않음)
8건 모두 실패(KILLED): 목록 정렬 반전, 태그 필터 무시, 태그 링크 경로 변경, 글쓴이 1명만 표시, 없는 태그 안내 제거, 태그 목록 3개로 자름, 상세 태그 숨김, 상세 날짜 숨김.
