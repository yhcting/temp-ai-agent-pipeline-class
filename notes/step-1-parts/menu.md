# 1단계 부분 보고 — 영역 menu

request.md "유지할 기능": 메뉴 — 홈과 위 메뉴로 모든 화면에 간다. 좁은 화면에서는 ☰ 단추로 메뉴가 열린다.

## 1. 만든 파일
- `tests/test_menu.py`
- `tests/capture/menu.py` (실행: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -W ignore -m tests.capture.menu`)
- `tests/golden/menu_links.json`, `tests/golden/menu_browser.json`

## 2. 테스트 수와 결과
| 종류 | 개수 | 내용 |
|:---|:---|:---|
| HTTP(client) | 42 | 홈 메뉴 링크(글자·href·순서) 1, 하위 메뉴 없음 1, 로고 1, 메뉴 목적지 6(200 + 탭 제목 + h1), 모든 공개 페이지 30곳의 메뉴·로고 동일, 404(DEBUG=False의 404.html) 1, /test404/ 1, 홈에서 링크만 따라가 닿는 화면 집합 1 |
| 브라우저(Chromium) | 15 | 1280에서 단추 없이 메뉴 보임 1, 폭 375·767·768·1280별 단추/메뉴 보임 상태 4, 375에서 접힘→열림→접힘 1, aria-expanded 1, 375에서 ☰ 연 뒤 항목 6개 각각 클릭해 이동 6, 1280에서 항목 클릭 이동 1, 안쪽 화면에서 로고 클릭 1 |
| 합계 | 57 | `pytest tests/test_menu.py -q -p no:warnings` 연속 실행 모두 `57 passed` (약 31초) |
(visual과 합쳐 `tests/test_menu.py tests/test_visual.py` 138 passed를 3회 반복해 확인한 결과는 visual.md 참고.)

## 3. 골든과 캡처
- `menu_links.json`: 홈의 로고·상단 메뉴(글자→href), 메뉴 목적지별 {상태, `<title>` 글자, h1}, 라이브 페이지 30곳+404+/test404/의 메뉴·로고(전부 홈과 동일함을 캡처 때 확인), 홈에서 링크 BFS로 닿는 경로(38개)와 못 닿는 라이브 페이지(0개).
- `menu_browser.json`: 폭별(375/767/768/1280) 단추·메뉴 보임 상태, 375px에서의 열기/닫기 관찰, Chromium 159.0.8154.6.
- 둘 다 `env`에 Django 4.0.10 / Wagtail 2.16.3 / Python 3.10.22 기록.

## 4. 이 테스트가 어떤 변경이면 실패하는가
- 메뉴 항목의 추가·삭제·순서 변경·이름 변경·href 변경, 하위 메뉴가 생김 → test_home_top_menu_links / no_submenus / every_live_page.
- 메뉴 목적지가 200이 아니거나 제목(`<title>`·h1)이 바뀜 → test_menu_destination_reachable_with_golden_title. (탭 제목에 "Wagtail demo bakery" 접두어가 붙는 현재 동작 포함.)
- 특정 화면에서 메뉴/로고가 빠짐(예: 404 템플릿이 base를 안 씀, 컨텍스트에 request가 없어 메뉴 태그가 실패) → every_live_page, not_found.
- 로고 링크가 "/"가 아니거나 홈 제목이 바뀜 → home_logo, 브라우저 로고 테스트.
- 어떤 페이지가 링크로 닿지 않게 되거나(목록·태그 링크 소실), 태그 링크의 리다이렉트(/blog/tags/x → /blog/tags/x/)가 바뀜 → test_all_screens_reachable.
- jQuery/bootstrap.js 제거 후 ☰가 안 열림, 처음부터 열려 있음, 안 닫힘, 넓은 화면에서도 단추가 보임/좁은 화면에서 메뉴가 항상 보임, 접힘 기준폭(767/768)이 달라짐, 열린 메뉴 항목 클릭이 안 먹힘 → 브라우저 테스트들. aria-expanded 미갱신 → test_toggle_button_reports_expanded_state(별도 테스트라 구분됨).

## 5. 브라우저 셀렉터와 특이사항
- 클래스·id·data-* 에 의존하지 않는다. 사용한 것: 메뉴 영역 = `role=navigation` 이름 "Primary site navigation"(aria-label, 숨겨진 상태 접근을 위해 include_hidden), 항목 = 보이는 글자(exact), ☰ 단추 = `role=button` 이름 /Mobile menu|Toggle navigation/ (aria-label과 sr-only 글자). HTTP 쪽 파싱도 `nav[aria-label="Primary site navigation"]` 안의 `a[href]`만 사용.
- 특이사항(고치지 않고 고정): ① 메뉴 링크가 `role="menuitem"`(role=link 아님)이라 role=link 로케이터로는 못 찾는다 → 글자로 찾음. ② DEBUG=True에서는 존재하지 않는 주소가 Django 기술 404 화면이다. 사이트의 404.html은 DEBUG=False(또는 개발용 `/test404/`, 상태 200)에서만 나온다. 테스트는 `settings.DEBUG=False`로 실제 404.html(상태 404, 메뉴 있음)을 확인한다. ③ /test404/의 `<title>`은 "Wagtail demo bakery"뿐이다(404.html의 title 블록이 head.html include 때문에 안 먹음). ④ 시드 데이터에는 하위 메뉴(드롭다운)가 없다(top_menu_children 코드는 있지만 실행 안 됨). ⑤ 헤더 검색 폼 action은 `/search`(슬래시 없음, `name=q`)이고 301 → `/search/`로 간다(검색 영역 소관, 여기서는 고정 안 함).
- 정규화: 없음(글자는 `tests.helpers.text`의 공백 정리만).

## 6. 못 한 것·결정 필요
- 폭 767/768 경계(Bootstrap 3 기본 접힘 기준)를 고정했다. 승급 때 CSS를 바꾸려면 이 두 케이스가 실패한다(요구가 "화면이 원본과 같다"이므로 의도).
- 다른 사이트 메뉴 하위(드롭다운)는 시드에 없어 테스트하지 못했다.
- 변이 실험은 하지 않았다(메인 몫).
