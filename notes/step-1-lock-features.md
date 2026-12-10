# 1단계 — 기능 고정 (완료 2026-12-10)

계획: `notes/plan.md` §2. 앞 단계: `notes/step-0-prepare.md`.
영역별 세부 기록(서브에이전트가 각자 작성): `notes/step-1-parts/<영역>.md`. 이 문서는 인프라와 전체 결과를 담는다.

## 1. 테스트 인프라 (완료)

| 파일 | 역할 |
|:---|:---|
| `pytest.ini` | `DJANGO_SETTINGS_MODULE=tests.settings_test`, `django_debug_mode=true`, 마커 `browser` |
| `tests/settings_test.py` | dev 설정 + 골든 DB를 임시 폴더로 복사해 사용 + debug toolbar 미들웨어 제거 |
| `tests/conftest.py` | `client`(호스트 `127.0.0.1:8000`), `bakery_server`(별도 프로세스 runserver, 브라우저용), 모든 테스트에 DB 접근(트랜잭션 롤백), 골든 DB 불변 검사 |
| `tests/helpers.py` | `load_golden`, `save_golden`(캡처 전용), `soup`, `text` |
| `tests/capture/_env.py` | 캡처 스크립트 시작 코드. `python -m tests.capture.<영역>` 으로 실행 |
| `tests/test_infra.py` | 인프라 점검 3개 |

### 인프라 설계에서 알게 된 것
1. **호스트**: Django 기본 테스트 호스트 `testserver`로는 Wagtail이 Site를 못 찾아 홈이 404다(Site 레코드가 `127.0.0.1:8000`이고 기본 사이트 표시가 없다). 그래서 `client`가 `HTTP_HOST='127.0.0.1:8000'`로 요청한다. API의 `detail_url`이 `http://127.0.0.1:8000/...`인 것과 같은 이유다.
2. **`live_server` 사용 금지**: pytest-django의 `live_server`는 테스트 종료 때 DB를 전부 비운다(첫 시도에서 복사본의 페이지가 0개가 됐다). 브라우저 테스트는 `bakery_server`(별도 프로세스)를 쓴다.
3. 테스트는 DEBUG=True로 돈다(dev 설정과 같은 조건; 미디어·favicon 라우트 포함). 테스트 클라이언트의 응답에는 debug toolbar가 없다.
4. 비ASCII 출력 오류를 피하려고 항상 `PYTHONIOENCODING=utf-8`을 붙인다.

### 실행
```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest -q -p no:warnings                # 전체
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_blog.py -q -p no:warnings
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.blog                         # 골든 캡처(1단계에서 1회)
```

### 인프라 점검 결과
| 종류 | 테스트 | 결과 |
|:---|:---|:---|
| 데이터 | 복사본의 페이지 31·이미지 37 | 통과 |
| 통합(HTTP) | 홈 200, toolbar 없음 | 통과 |
| 브라우저 | Chromium 375px로 홈 열기 | 통과 |
3회 연속 3 passed. 골든 DB 해시 불변, 잔여 서버 프로세스·임시 폴더 없음.

## 2. 결정 기록 (사용자 결정과 메인 에이전트의 인프라 결정을 구분해 적는다)

| 날짜 | 결정 | 결정자 | 내용·이유 | 반영 위치 |
|:---|:---|:---|:---|:---|
| 2026-12-10 | 검색 관련도 순위는 정당하게 달라질 수 있으면 받아들인다 | 사용자 | API의 `?search=`(order 없음) 결과 순서는 SQLite FTS 순위에 달려 있어 Wagtail 8.1에서 검색 백엔드·토크나이저가 바뀌면 달라질 수 있다. 순서는 고정하지 않는다. 그 외(상태·헤더·`total_count`·항목 개수·limit/offset 없을 때 항목 전체 내용)는 그대로 요구한다 | `tests/test_api.py` `replay_search_without_ranking` (303개 3회 연속 통과 확인). 후속: 다른 영역(검색 화면)도 같은 원칙을 적용하는지 합칠 때 확인 |
| 2026-12-10 | 브라우저 테스트에 `live_server`를 쓰지 않고 별도 프로세스 서버(`bakery_server`)를 쓴다 | 메인(인프라) | `live_server`가 종료 때 DB를 비워 골든 복사본이 0페이지가 됨을 실제로 겪었다 | `tests/conftest.py` |
| 2026-12-10 | 테스트 클라이언트 호스트를 `127.0.0.1:8000`으로 한다 | 메인(인프라) | `testserver`로는 홈이 404. Site 레코드 호스트와 같게 맞춤. API의 `detail_url`과도 일치 | `tests/conftest.py`, `tests/capture/_env.py` |
| 2026-12-10 | 테스트 시작 때 DB 복사본에 `migrate`를 돌린다 | 메인(인프라) | 2단계에서 테스트·인프라를 고칠 수 없으므로 미리 넣는다. 현재 판에서는 적용할 것이 없어 무동작이고, 목표 판이 스키마 마이그레이션을 요구하면 복사본에만 적용된다. 골든 원본은 건드리지 않는다 | `tests/conftest.py` `django_db_setup` |
| 2026-12-10 | 캡처 스크립트 종료 때 DB 연결을 닫는다 | 메인(인프라) | 임시 복사본 폴더가 Windows에서 안 지워지는 문제(서브에이전트 보고) | `tests/capture/_env.py` |
| 2026-12-10 | 앱 라벨이 승급에서 바뀌는 것은 정당한 차이로 인정한다 (D3) | 사용자 | Wagtail 3 이후 `wagtail.core`→`wagtail` 이전 등. 타입별 수 비교에서 앱 라벨을 떼고 모델 이름(`page`, `blogpage` 등)만 비교한다. 개수와 값은 그대로 요구한다 | `tests/test_data.py` `_by_model` (data 42개 통과 확인) |
| 2026-12-10 | JS 교체는 최소안으로 한다. "화면이 원본과 같다"를 지켜야 한다 | 사용자 | ☰ 접기 동작만 jQuery 없는 순수 JS로 바꾸고 Bootstrap 3.x CSS는 그대로 둔다. Bootstrap 5 전면 교체는 하지 않는다. 화면 대조(스크린샷 비교)가 통과 조건 | 2단계 §3.2, `tests/test_visual.py` |
| 2026-12-10 | D1·D2·D4·D5·D6은 제안대로 | 사용자 | D1·D2: 현재 동작 고정, 후속 과제로 기록. D4: 현재 동작 유지(승급으로 달라지면 앱 코드를 되돌림). D5: 승급 후 200이 되면 정당한 개선. D6: 검색 결과 화면의 순서까지 요구 | 이 표 |

### 항목별 상태 (D1~D6: D3 해결, 나머지는 제안대로 확정; 아래 표는 배경 설명)
| # | 항목 | 현재 상태 | 제안 |
|:---|:---|:---|:---|
| D1 | 문의 폼의 오류 문구가 "제목" 칸에만 나온다(`form_page.html`이 `form.subject.errors`만 출력). 이름·이메일 등이 비었거나 형식이 틀려도 서버 응답에는 오류 문구가 없고 브라우저 `required`·`type=email`에 기댄다 | 현재 동작 그대로 고정함. 승급 중 고치지 않는다 | 승급 범위 밖의 개선 사항이므로 그대로 두고, 3단계 보고서에 후속 과제로 남긴다 |
| D2 | 현재 사이트의 `?search=bread&search_operator=xx`가 500을 낸다(Wagtail이 ValueError를 처리하지 않음) | 계약으로 부적절해 골든에서 제외 | 같음 — 후속 과제로 기록 |
| D3 | (해결) 앱 라벨 변경 인정 — 위 결정 기록 참조 | 해결 | — |

| D4 | 태그 필터 화면(`/blog/tags/<slug>/`)은 `page` 컨텍스트 없이 렌더링되어 `<title>`이 "Wagtail demo bakery"뿐이고 h1·위쪽 태그 목록이 없다. 글 순서도 `/blog/`(최신순)와 달리 페이지 트리 순 | 현재 동작 그대로 고정함. 승급 후 h1이 생기면 테스트가 실패한다 | 승급 범위 밖의 개선으로 보고 그대로 둔다. 실패하면 앱 코드를 되돌려 현재 동작을 유지한다 |
| D5 | 공백만 있는 검색어(`q=%20%20`)가 현재 500(wagtail DB 백엔드 AttributeError) | 버그라 고정하지 않았고 테스트 없음 | 승급 후 200이 되면 정당한 개선으로 받아들인다(별도 결정 불필요). 후속 과제로 기록 |
| D6 | 검색 결과 순서는 관련도가 아니라 페이지 트리 순(빵, 매장, 블로그) — 뷰가 id 목록으로 Page를 다시 조회하기 때문. 검색 화면 테스트는 이 순서까지 단언한다. 사용자 결정(검색 관련도 순위 완화)과의 관계: 이 순서는 백엔드 순위가 아니라 뷰 코드가 정하므로 승급해도 같아야 한다 | 순서까지 고정 | 유지. 단 승급 후 순서가 바뀌면 앱 코드 변화가 원인인지, 검색 백엔드가 돌려주는 id 집합 순서의 영향인지 구분해 보고 |
| D7 | 매장 영업 상태가 화·목요일에는 항상 "closed"다. `DAY_CHOICES`가 `TUES`/`THUR`인데 `strftime('%a').upper()`는 `TUE`/`THU`라서 영업시간이 적혀 있어도 닫힘으로 나온다 | 현재 동작 그대로 고정함(골든에 포함). 승급 후에도 이 동작이어야 통과한다 | **제안: 유지**(request.md "그대로여야 한다"에 따름). 후속 과제로 기록. **사용자 확정 대기** |
| D8 | media 디렉터리(`bakerydemo/media/`, git 무시)가 공유 상태다. 렌디션 파일이 테스트를 돌릴 때마다 쌓인다(현재 1600여 개). 새 환경에서 media가 비어 있으면 목록 이미지 테스트가 404로 실패할 수 있다 | 정리하지 않음 | 2단계 시작 때 `bakerydemo/base/fixtures/media`에서 media 준비 절차를 확인한다. 3단계 끝에 쌓인 렌디션을 정리할지 사용자에게 묻는다 |

### 영역별 완료 현황
| 영역 | 상태 | 비고 |
|:---|:---|:---|
| api | 완료 | 303개, 3회 연속 통과(순위 완화 후에도). `notes/step-1-parts/api.md` |
| contact · data | 완료 | 66개, 3회 연속 통과. `notes/step-1-parts/contact.md`, `data.md` |
| menu · visual | 진행 중 | |
| blog · search | 완료 | 81개(blog 38, search 43), 3회 연속 통과. `notes/step-1-parts/blog.md`, `search.md`. 브라우저 1개(헤더 검색창) 포함 |
| breads · locations | 완료 | 63개(breads 39, locations 24), 3회 연속 통과. 영업 상태 328건(freezegun으로 시각 고정). 브라우저 2개 포함. `notes/step-1-parts/breads.md`, `locations.md` |

## 3. 최종 검증 결과

### 3.1 테스트 종류와 개수 (전체 651개, legacy 환경 Wagtail 2.16.3 · Django 4.0.10 · Python 3.10.22)
| 영역 | 파일 | 개수 | 종류 | 지키는 것 |
|:---|:---|--:|:---|:---|
| 인프라 | `test_infra.py` | 3 | 데이터 1, HTTP 1, 브라우저 1 | 복사본 DB 수치, 홈 200, Chromium 기동 |
| 메뉴 | `test_menu.py` | 57 | HTTP 42, 브라우저 15 | 메뉴 항목·링크·도달, ☰ 접힘/열림/닫힘, 폭 767/768 경계 |
| 화면 | `test_visual.py` | 81 | 브라우저 24, 데이터 1, 비교 함수 검증 56 | 12개 화면 × 데스크톱·모바일 스크린샷 대조 |
| 블로그 | `test_blog.py` | 38 | 데이터 1, HTTP 37 | 목록 순서, 태그 13개 필터, 상세, 이상한 주소 |
| 검색 | `test_search.py` | 43 | 데이터 2, HTTP 40, 브라우저 1 | 글·빵·매장 검색 결과와 순서, 쪽 번호, 헤더 검색창 |
| 빵 | `test_breads.py` | 39 | 데이터 1, HTTP 37, 브라우저 1 | 원산지·종류, 목록 순서, 이미지 200 |
| 매장 | `test_locations.py` | 24 | 데이터 2, HTTP 21, 브라우저 1 | 영업시간, 영업 상태 328건(시각 고정) |
| 문의 | `test_contact.py` | 21 | HTTP/데이터 20, 브라우저 1 | 폼 구성, 감사 화면, 저장, 메일, CSRF |
| 데이터 | `test_data.py` | 42 | 데이터 | 페이지·이미지 수와 내용, 트리, 사이트 설정 |
| API | `test_api.py` | 303 | HTTP | `/api/v2/{pages,images,documents}/` 응답 전체 |
| 합계 | | 651 | | |

### 3.2 실행 결과
| 확인 | 결과 |
|:---|:---|
| 전체 3회 연속 (`pytest -q`) | 651 passed ×3 (각 약 103초). 건너뜀·xfail 없음 |
| 골든 DB 해시 | 불변 (세션 시작·끝 자동 검사 통과) |
| 앱 코드 변경 | 없음 (`git status`에 `bakerydemo/` 아래 변경 없음) |

### 3.3 변이 확인 (테스트가 진짜로 지키는지)
저장소를 임시 폴더로 복사한 곳에서, 앱 코드·템플릿·설정·DB를 일부러 망가뜨리고 해당 영역 테스트가 실패하는지 확인했다(`pytest -x`). 작업 트리는 건드리지 않았다.

| 영역 | 건수 | 결과 | 예 |
|:---|--:|:---|:---|
| blog·search (서브에이전트 수행) | 20 | 전부 실패(=잡음) | 정렬 반전, 태그 필터 무시, 검색 대상에서 매장 제외, 파라미터 이름 변경 |
| menu | 3+1 | 전부 잡음 | 메뉴 3개만 표시, ☰ 접기 속성 제거, jQuery 제거, bootstrap.js 제거 |
| visual | 1 | 잡음 | body 위쪽 30px 밀림 |
| breads | 2 | 잡음 | 원산지 숨김, 목록 정렬 반전 |
| locations | 4 | 잡음 | 영업 종료·시작 정각 경계 변경, 영업시간 숨김, is_open 항상 True |
| contact | 2 | 잡음 | 감사 화면 본문 제거, csrf_token 제거 |
| api | 4 | 잡음 | limit 최대값 변경, 이미지 엔드포인트 제거, 절대 URL 설정, 페이지 비공개 |
| data | 2 | 잡음 | 이미지 삭제, 빵 제목 변경 |
| 합계 | 39 | 살아남은 변이 0 | |

주의할 점: **bootstrap.js만 제거**하는 변이(M05)는 화면(스크린샷) 테스트를 통과한다. 레이아웃은 그대로이고 ☰ 동작만 깨지기 때문이다. 이것은 메뉴의 브라우저 테스트가 잡는다(확인함). 즉 ☰ 동작은 화면 테스트가 아니라 메뉴 테스트가 지킨다.

### 3.4 화면 비교의 허용 오차 (visual, 서브에이전트 보고에서)
- 이미지 크기(너비×높이)는 정확히 같아야 한다.
- 8×8 칸 평균에서 채널 차이가 16/255를 넘는 칸이 3개를 넘으면 실패한다.
- 같은 머신·같은 Chromium에서 24장을 3회 캡처했을 때 화소가 완전히 같았다.
- 검증: 통과해야 하는 변형(JPEG q75, 블러 0.5px, 0.5px 이동)은 통과, 실패해야 하는 변형(본문 20px 밀림, 1px 옆 이동, 페이지 길이 +30px, 메뉴·로고·글 한 줄·이미지 영역·☰ 단추 삭제)은 전부 실패.
- 한계: 임계값(16)이 시험한 잡음 최대치(16)와 맞닿아 있다. **2단계 환경의 Chromium이 다르면 글자 렌더링 차이로 정상 화면이 실패할 수 있다.** 그래서 2단계에서도 같은 Chromium(159.0.8154.6)을 쓴다(아래 §4).

## 4. 2단계 작업자가 알아야 할 것
1. 테스트는 모두 `tests/` 아래에 있고 2단계에서 수정 금지다. `tests/golden/`도 같다. 골든 PNG 24장은 약 25MB(전체 `tests/golden` 25MB).
2. 목표 환경(`.venv312`)에서 같은 명령으로 돌린다: `.venv312/Scripts/python.exe -m pytest -q -p no:warnings` (`PYTHONIOENCODING=utf-8`).
3. **Playwright의 Chromium을 같게 유지한다.** 브라우저는 `%LOCALAPPDATA%\ms-playwright`에 설치되어 있고 Playwright 판이 달라지면 다른 Chromium을 요구할 수 있다. `requirements/test.txt`의 `pytest-playwright`/`playwright`를 현재 설치된 1.65.3으로 맞추는 것을 우선 검토한다(같은 판이면 같은 Chromium 159를 쓴다).
4. 테스트는 시작 시 DB 복사본에 `migrate`를 돌리므로 스키마 마이그레이션이 필요한 승급도 테스트 안에서 처리된다. 데이터 보존은 `test_data.py`가 지킨다.
5. 테스트가 쓰는 `tests/settings_test.py`는 `bakerydemo.settings.dev`를 가져온다. dev 설정이 승급으로 import 오류를 내면 앱 코드(설정)를 고친다. debug toolbar 미들웨어는 문자열에 `debug_toolbar`가 든 항목만 제거한다.
6. 테스트가 쓰는 앱 라벨은 `wagtailcore` 계열이다. 라벨이 바뀌어도 타입별 수는 모델 이름만으로 비교한다(D3). 그 외 `apps.get_model('wagtailcore', ...)`는 라벨이 바뀌면 실패할 수 있다 — 그때는 보고한다.
7. 알려진 한계(테스트가 잡지 못하는 것): 검색 결과 다음 쪽 화면(도달 불가), 모바일 폭의 헤더 검색창, 태그 있는 이미지·문서·초안 페이지(시드에 없음), 지도(외부 요청 차단), 빵의 재료 목록(시드가 비어 있음).

## 5. 열린 결정 (2단계 진행에는 영향 없음)
| # | 항목 | 현재 처리 |
|:---|:---|:---|
| D7 | 화·목요일 영업 상태가 항상 "closed" | 유지(제안). 사용자 확정 대기. 승급으로 코드가 고쳐져 달라지면 되돌린다 |
| D8 | media 디렉터리에 렌디션 파일 누적 | 3단계 끝에 정리 여부를 묻는다 |
| — | 골든 PNG 25MB | git에 포함(사용자 결정: golden 포함). 용량 문제가 되면 WebP 등으로 줄일 수 있다 |
