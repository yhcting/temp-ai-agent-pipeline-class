# 실행 계획 — bakerydemo 현대화 (Wagtail 2.16 → 8.1 · Django 4.0 → 6 · Python 3.12)

이 문서는 `notes/request.md`(무엇을, 왜)를 **어떻게** 진행할지 정리한 실행 계획이다.
서브에이전트는 자기 단계의 절만 읽어도 작업할 수 있어야 한다. 규칙 충돌 시 우선순위: `notes/request.md` > 이 문서 > `AGENTS.md`(일반 원칙).

---

## 0. 전체 구조와 불변 규칙

### 0.1 단계 개요

| 단계 | 이름 | 핵심 산출물 | 끝났다고 말할 수 있는 조건 |
|:---|:---|:---|:---|
| 0 | 준비 | Python 3.12 환경, 골든 DB, 현재 판 기동 확인, `CLAUDE.md` | §2 검증 통과 |
| 1 | 기능 고정 | `tests/`, `tests/golden/`, 기준점 커밋·태그 `baseline` | 현재 판(2.16)에서 전부 통과 + 변이 확인 |
| 2 | 일괄 승급 | 목표 판 설치, 코드 수정, 프런트 JS 교체 | 완료 조건 4개 중 1~3 충족 |
| 3 | 마무리 | 리뷰·정리, 커밋, PR | 완료 조건 4개 모두 참 |

### 0.2 불변 규칙 (모든 서브에이전트 공통)

1. **2단계·3단계에서 `tests/` 와 `tests/golden/` 은 수정하지 않는다.** 테스트가 실패하면 앱 코드를 고친다. 테스트 자체가 잘못됐다고 판단되면 고치지 말고 메인 에이전트(사용자)에게 보고한다.
2. **기대값은 "지금 사이트가 실제로 낸 결과"다.** 코드를 읽고 추측한 값, 문서에서 가져온 값을 쓰지 않는다. 반드시 현재 판(2.16)을 실행해 캡처한다.
3. **골든 DB(`golden/db.sqlite3`)는 읽기 전용이다.** 실행·마이그레이션은 항상 복사본에서 한다.
4. **`AGENTS.md` 원칙을 따른다**: 가정 금지, 최소 변경, 요청 외 리팩터링 금지, 성공 기준을 검증 가능하게. 이미 있던 죽은 코드는 지우지 말고 보고만 한다.
5. **비밀값을 새로 만들거나 커밋하지 않는다.** (현재 `settings/base.py`의 `SECRET_KEY`·Google Maps 키는 upstream 공개 데모 값이다. 승급 중 건드리지 않고 최종 보고에서 환경변수화를 권고만 한다.)
6. **푸시·PR·태그 삭제 등 외부에 영향을 주는 행동은 사용자 확인 후에만** 한다. `/ship`은 사용자가 직접 입력한다.
7. 한 번에 한 가지만 바꾼다. 실패 원인을 분리할 수 있어야 한다.

### 0.3 현재 저장소 사실 (2026-12-10 기준, 직접 확인한 것)

- 위치: `D:\Study\pipe\lab\modernize\bakerydemo`, 브랜치 `main`, 원격 `origin` = `yhcting/temp-ai-agent-pipeline-class` (public).
- 첫 커밋 `e6ce35a` = 원본 그대로(upstream `64a1021`, 2022-04-11).
- 시스템 Python은 **3.10.22**. Python 3.12는 아직 없다. 도커 없음. Node 있음. Windows + Git Bash/PowerShell.
- 기존 `.venv/` 가 있다(uv 스타일). 원본 판(2.16)이 설치된 환경인지는 0단계에서 확인한다.
- DB: 프로젝트 루트의 SQLite 파일 `bakerydemodb` (git 무시 대상).
- 앱: `bakerydemo.base`, `blog`, `breads`, `locations`, `search`. 설정: `bakerydemo/settings/{base,dev,production}.py`.
- URL: `django-admin/`, `admin/`, `documents/`, `search/`, `sitemap.xml`, `api/v2/`(pages·images·documents), `__debug__/`, 나머지는 wagtail 페이지 서빙.
- 프런트: `templates/base.html`이 `static/js/jquery-1.12.4.min.js`, `bootstrap.min.js`(3.3.7) 로드. 그 외 `html5shiv`, `respond.min.js`. CSS는 `static/css/bootstrap.min.css`.
- 테스트: 0개. flake8 설정만 있음(`setup.cfg`, max-line-length 120).
- 코드가 이미 옛 API를 쓰는 곳(승급 시 깨질 것으로 예상): `wagtail.core` import(→ `wagtail`), `wagtail.contrib.modeladmin`(제거/대체), `wagtail.contrib.search_promotions`, `urls.py`의 `django.conf.urls`/`url()` 계열, `debug_toolbar` 무조건 include, `requirements/production.txt`의 낡은 핀(`psycopg2<3`, `whitenoise<5.1`, `boto3==1.9`, `elasticsearch==5.5.3`).
  *이는 예상이다. 실제로 무엇이 깨지는지는 2단계에서 테스트가 알려준다.*

### 0.4 확인이 필요한 가정 (2단계 시작 전에 해소할 것)

- **목표 판 이름**: request.md는 "Wagtail 8.1 · Django 6"이라 적었다. 2단계 시작 때 `uv pip index versions wagtail` 등으로 PyPI에 실제로 있는 최신 판과 호환 Django 범위를 확인하고, 실제와 다르면 **사용자에게 보고하고 목표를 확정**한 뒤 진행한다. 임의로 낮추지 않는다.
- **Elasticsearch 사용 여부**: 개발 설정(`dev.py`/`base.py`)은 DB 검색 백엔드를 쓰는지 확인한다. production 전용 의존성은 이번 승급 범위 밖일 수 있다(0단계에서 판단해 보고).

---

## 1. 0단계 — 준비

**담당**: 메인 에이전트 또는 서브에이전트 1개 (순차 작업, 병렬화 이득 없음)

### 작업

1. **Python 3.12 확보**: `uv python install 3.12`. `uv python list`로 확인.
2. **기준 환경 확인**: 원본 판으로 돌릴 환경을 하나 정한다.
   - 기존 `.venv`에 `wagtail==2.16.*`, `Django 4.0.*`이 설치돼 있는지 `pip list`로 확인.
   - 아니면 `uv venv --python 3.10 .venv-legacy` 후 `requirements.txt` 설치. (Pillow 9.5가 3.10용 wheel이 있다. 3.12에는 없다 — 이것이 request.md가 말한 문제의 실제 사례다.)
   - 이후 모든 1단계 작업은 이 **legacy 환경**에서 한다.
3. **골든 DB 보존**: `bakerydemodb` → `golden/db.sqlite3` 로 복사(`golden/` 디렉터리 생성). SHA-256을 `golden/db.sqlite3.sha256`에 기록. 이 파일은 읽기 전용(Windows: `attrib +R`)으로 둔다.
   - `golden/`을 git에 포함할지(≈1.2MB) 사용자와 결정. 기본 제안: **포함**(재현성). 미디어 파일은 `bakerydemo/base/fixtures/media`가 이미 추적 중이다.
   - DB가 비어 있거나 데이터가 없으면 `python manage.py load_initial_data`로 채운 뒤 복사한다. 이 경우 그 사실을 기록한다.
4. **현재 판 기동 확인**: legacy 환경에서 `python manage.py migrate` (복사본 DB 대상) → `runserver` → `/`, `/blog/`, `/breads/`, `/locations/`, `/api/v2/pages/` 가 200인지 확인. (`/run` 스킬 사용 가능.)
5. **수치 기록** (`golden/counts.json`): 현재 DB의 페이지 수(`wagtailcore_page`), 이미지 수(`wagtailimages_image`), 타입별 페이지 수(블로그 글·빵·매장), 태그 수. 방법은 `manage.py shell` 또는 `sqlite3`. 이후 완료 조건 3번의 비교 기준이다.
6. **`CLAUDE.md` 작성**: 이 문서의 §0.2 불변 규칙, 실행 명령(환경 활성화·테스트·서버 기동), 완료 조건 4개를 요약해 넣는다. `AGENTS.md`와 중복되는 일반 원칙은 복사하지 말고 참조만 한다.
7. **안전한 기본 권한** 설정(선택): `/fewer-permission-prompts` 로 `uv`, `pytest`, `manage.py`, 읽기 전용 `git` 명령을 허용 목록에 추가.

### 검증 (모두 참이어야 통과)

- [ ] `uv python list` 에 3.12 가 있다.
- [ ] legacy 환경에서 `pip list` 가 Django 4.0.x, wagtail 2.16.x 를 보인다.
- [ ] `golden/db.sqlite3` 와 `golden/counts.json` 이 있고 sha256이 기록됐다.
- [ ] legacy 서버가 기동되고 위 5개 URL이 200이다.
- [ ] `git status` 가 의도한 파일만 변경으로 보인다.

---

## 2. 1단계 — 기능 고정 (특성화 테스트)

**목표**: 판을 올리기 전에, 현재 사이트의 동작을 테스트로 못 박는다. 이 테스트가 2단계의 유일한 심판이다.

### 2.1 테스트 인프라 (먼저, 순차, 메인 에이전트 또는 서브에이전트 1개)

- `requirements/test.txt` 신설(또는 `pyproject`): `pytest`, `pytest-django`, `beautifulsoup4`(HTML 파싱), `playwright`+`pytest-playwright`(☰ 메뉴용). 테스트 의존성은 앱 의존성과 분리해 두고, **2.16과 목표 판 양쪽에서 설치 가능한 판**을 고른다.
- `pytest.ini`: `DJANGO_SETTINGS_MODULE=bakerydemo.settings.dev`, `testpaths=tests`.
- `tests/conftest.py`:
  - **골든 DB 복사본**을 임시 위치에 만들어 `DATABASES`를 그쪽으로 지정하는 픽스처(테스트가 골든 원본을 절대 쓰지 않게). 마이그레이션이 필요하면 복사본에 대해서만 실행.
  - 데이터를 테스트 안에서 새로 만들지 않는다. **실제 시드 데이터(페이지·이미지)를 대상으로** 단언한다(그래야 "DB 데이터 그대로"도 함께 검증된다).
  - `client` 로 충분한 테스트와 브라우저가 필요한 테스트를 마커로 구분: `@pytest.mark.browser`.
- 골든 캡처 도구 `tests/capture.py` (선택): 현재 판에서 응답을 읽어 `tests/golden/*.json|html` 로 저장하는 스크립트. **캡처는 legacy 환경에서 1회만 실행하고 결과를 커밋한다.** 이후 재생성 금지(§0.2-1).

### 2.2 기능별 테스트 작업 (병렬 가능 — 서로 다른 파일을 만들므로 충돌 없음)

각 서브에이전트는 **자기 파일만** 만든다. 공통 인프라(`conftest.py`)는 읽기만 한다. 변경이 필요하면 메인 에이전트에 요청.

| # | 영역 | 파일 | 확인할 것 (request.md "유지할 기능" 대응) |
|:--|:---|:---|:---|
| A | 메뉴 | `tests/test_menu.py` | 홈과 상단 메뉴 링크로 모든 주요 화면(블로그·빵·매장·소개 등)에 도달(각 링크 200). 링크 목록은 현재 렌더링 결과에서 캡처. **☰ 단추**: 좁은 뷰포트(예: 375px)에서 처음엔 메뉴가 접혀 있고, 단추를 누르면 열린다 → Playwright `browser` 마커. |
| B | 블로그 | `tests/test_blog.py` | 목록 순서(제목 목록을 골든으로 고정). 태그 링크를 누르면 그 태그의 글만 남는다(태그별 기대 글 집합을 현재 사이트에서 캡처). 태그 하나 이상 + 존재하지 않는 태그의 동작도 현재 결과 그대로 고정. |
| C | 빵 | `tests/test_breads.py` | 빵 상세마다 **원산지·종류**가 보인다(전체 빵의 (제목, 원산지, 종류) 표를 골든으로). 목록 페이지네이션이 있으면 그 동작도. |
| D | 매장 | `tests/test_locations.py` | 매장 상세의 **영업시간**과 **영업 상태 문구**(열림/닫힘 류). 시간에 의존하므로 **현재 시각을 고정**(freezegun 등)하거나 문구 생성 로직의 시간 입력을 고정해서 결정적으로 만든다. 고정한 시각을 골든 파일에 명시. |
| E | 검색 | `tests/test_search.py` | `/search/?query=...` 에 대해 **글·빵·매장** 각각 맞는 결과가 나온다. 쿼리 몇 개(각 타입을 잡는 단어, 결과 없는 단어, 빈 쿼리)와 결과 제목 집합/순서를 골든으로. |
| F | 문의 | `tests/test_contact.py` | 문의 폼 페이지 GET → 필드 구성 확인. POST(유효 데이터) → **감사 화면**이 뜬다(landing 템플릿, 상태 코드/본문 문구). 유효하지 않은 입력의 동작도 고정. 폼 제출 데이터가 DB에 저장되는지(건수 증가)도 확인. |
| G | API | `tests/test_api.py` | `/api/v2/pages/` 응답의 **항목 이름과 값**이 그대로다. 골든 JSON(`tests/golden/api_pages*.json`)과 비교. 비교 대상: 최상위 키, `meta.total_count`, 각 항목의 키 집합과 값(`id`,`title`,`meta.type`,`meta.slug` 등). 필터(`?type=`, `?limit=`), `/api/v2/images/`, `/api/v2/documents/` 도 같은 방식. 날짜·절대 URL처럼 환경에 따라 달라지는 값은 **정규화 규칙을 문서화**해서 적용(값을 빼서 통과시키지 말 것). |
| H | 데이터 | `tests/test_data.py` | 페이지 수·이미지 수·타입별 수가 `golden/counts.json` 과 같다. 대표 페이지의 필드 값 몇 개(슬러그 트리 포함). |
| I | 화면 | `tests/test_visual.py` (browser) | 주요 화면 스크린샷을 `tests/golden/screens/`에 저장(데스크톱·모바일). 비교는 픽셀 완전일치가 아니라 **구조 비교(DOM 핵심 요소 존재) + 사람이 보는 스크린샷 대조**를 기본으로 한다. 픽셀 비교를 쓰면 허용 오차를 명시. |

### 2.3 단언 작성 지침 (서브에이전트 필독)

- 단언은 **사용자가 보는 것**에 건다: 응답 코드, 화면에 보이는 텍스트, 링크 목적지, API JSON. 내부 클래스명·쿼리 수·템플릿 이름처럼 구현에 묶인 것에 걸지 않는다(승급 때 정당하게 바뀔 수 있다).
- HTML 전체 문자열 비교는 하지 않는다(Wagtail이 마크업을 바꾸면 무의미하게 깨진다). BeautifulSoup으로 필요한 요소의 텍스트·`href`만 뽑아 비교한다.
- 기대값은 캡처한 골든 파일에서 읽는다. 테스트 코드에 숫자를 손으로 적지 않는다.
- 테스트 하나가 무엇을 지키는지 한 줄 docstring으로 쓴다(request.md의 어떤 항목인지).

### 2.4 검증 (병렬 작업 후 메인 에이전트가 수행)

1. **통과 확인**: legacy 환경에서 `pytest -q` 전부 통과, 건너뜀·`xfail` 없음.
2. **변이 확인(테스트가 진짜로 지키는지)**: 기능마다 한 곳씩 일부러 망가뜨리고(예: 블로그 정렬 반전, 빵 원산지 필드 숨김, API 필드 제거, 검색 대상에서 매장 제외, 감사 화면 템플릿 변경) 해당 테스트가 **실패하는지** 확인한 뒤 원복한다. 실패하지 않는 테스트는 보강한다. 이 과정은 변경을 커밋하지 않고 `git stash`/`git checkout`으로 원복.
3. **결정성**: 같은 테스트를 3회 연속 돌려 전부 통과(시간·순서 의존 제거).
4. **리뷰**: `/code-review high` 로 테스트 코드 품질 점검. 특히 "골든을 재캡처하거나 값을 느슨하게 만드는" 코드가 없는지.
5. **기준점 커밋**(사용자 승인 후): 테스트·골든·`golden/`(결정에 따라)·`CLAUDE.md`·`requirements/test.txt`를 커밋하고 `git tag baseline`. 여기가 §4의 롤백 지점이다.

### 검증 체크리스트

- [ ] 9개 영역 테스트 모두 legacy(2.16)에서 통과
- [ ] 변이 확인 8~9건 모두 "실패함"을 확인
- [ ] 3회 연속 통과
- [ ] `baseline` 태그 + 골든 DB 보존 확인(sha256 일치)

---

## 3. 2단계 — 일괄 승급

**전제**: `baseline` 태그가 있고, `pytest`가 legacy에서 전부 통과한다. 새 브랜치 `modernize/upgrade`에서 작업한다.

### 작업 순서

1. **목표 판 확정** (§0.4): PyPI에서 실제 최신 Wagtail과 그 요구 Django·Python 범위를 확인하고 요구사항과 대조. 불일치는 사용자에게 보고.
2. **새 환경**: `uv venv --python 3.12 .venv312`. legacy 환경은 건드리지 않는다(비교 기준으로 유지).
3. **의존성 정리** (`requirements/base.txt`, `production.txt`):
   - `Django`, `wagtail` 핀을 목표 판으로. 다른 패키지(`wagtailfontawesome`, `django-debug-toolbar`, `django-dotenv`)는 **목표 판과 호환되는 판 또는 대체**를 찾는다. 호환 판이 없으면 그 패키지를 어떻게 처리할지 사용자에게 선택지를 보고한다(대체/제거/포크).
   - `production.txt`는 이번 승급의 필수 범위가 아니다. 단, 3.12에서 설치 자체가 막히는 핀(`psycopg2`, `uwsgi`, `boto3==1.9`, `google-cloud-storage==1.20` 등)은 어떤 것이 막는지 목록으로 보고하고 **개발·테스트 경로를 우선** 살린다. 운영 배포 의존성의 대대적 개편은 사용자 승인 후.
   - `runtime.txt`, `Dockerfile`, `.travis.yml`, `.gitpod.*`의 Python 버전 표기는 마지막에 맞춘다(코드 동작과 무관하므로 후순위).
4. **설치와 첫 실패 확인**: `uv pip install -r requirements.txt` 후 `python manage.py check`, `pytest -q`. 실패 목록이 **작업 목록**이다.
5. **코드 수정 반복** (§3.1의 루프). 예상 작업 영역(실제는 테스트와 `check`가 알려 준다):
   - `wagtail.core.*` → `wagtail.*` import 이전 (`models.py`, `blocks.py`, `urls.py`, `wagtail_hooks.py`, 템플릿 태그).
   - `StreamField`/블록 정의 방식의 변경(`use_json_field` 등), 모델 필드·패널 API 변경 → **마이그레이션 필요 여부** 점검. 새 마이그레이션이 생기면 데이터 보존을 확인(§3.3).
   - `wagtail.contrib.modeladmin` 처럼 제거된 기능 → 현재 판의 대체 수단(예: snippet viewset)으로 이전. 사용자에게 보이는 기능이 유지되는지 확인.
   - `urls.py`: `debug_toolbar` 무조건 include → `DEBUG`일 때만(승급과 직접 관련이 있을 때만 수정, 그렇지 않으면 보고만).
   - Django 4.0→6 제거 항목(`USE_L10N`, `pytz`, 폐기된 settings·템플릿 태그 등).
   - 검색 백엔드·API 직렬화 차이로 인한 **API 응답 변화**: 골든과 달라지면 **앱 코드가 바뀐 의미를 되돌린다**(직렬화 필드 설정 등). 골든을 바꾸지 않는다.
6. **프런트 JS 교체** (아래 §3.2).
7. **마이그레이션과 데이터**(아래 §3.3).

### 3.1 수정 루프 (자동화 대상: `/loop` 또는 서브에이전트 1개가 담당)

```
반복:
  1) pytest -q -x   (실패 1건에서 멈춤, 가장 앞의 원인부터)
  2) 실패 원인을 분류: [앱 코드 비호환 | 의존성 | 설정 | 템플릿 | 테스트 환경 문제]
  3) 앱 코드/설정/템플릿에서 "최소 수정"을 한다. 테스트·골든은 수정 금지.
  4) 같은 테스트가 통과하는지 확인, 이전에 통과하던 테스트가 깨지지 않았는지 전체 재실행
  5) 의미 있는 단위로 커밋(메시지에 무엇이 어떤 이유로 바뀌었는지)
종료: 전체 통과. 또는 §4의 중단 조건에 해당.
```

- "테스트 환경 문제"(예: pytest-playwright 판 문제처럼 테스트 도구 자체가 새 환경에서 설치·실행되지 않음)는 **테스트의 기대값이 아닌 도구/설정**일 때만 최소 수정하고, 수정 내용을 사용자에게 보고한다. 기대값과 단언은 절대 바꾸지 않는다.
- 같은 테스트에서 **3회 연속 수정이 실패**하면 멈추고 원인·시도·가설을 보고한다.

### 3.2 프런트 지원 종료 JS 교체 (request.md 문제 3)

- 대상: `templates/base.html`의 jQuery 1.12.4, bootstrap.js 3.3.7, `html5shiv`, `respond.min.js`; `static/css/bootstrap.min.css`(3.x).
- 요구: **좁은 화면에서 ☰ 단추로 메뉴가 열리는 동작이 그대로**이고, 화면이 원본과 같아야 한다(완료 조건 2).
- 접근 선택지(착수 전 사용자에게 제안하고 결정받는다):
  - (가) **최소**: ☰ 접기 동작만 jQuery 없는 순수 JS(몇십 줄)로 교체하고, 지원 종료된 JS 파일 제거. CSS는 3.x 그대로 두어 화면 변화를 최소화. ← 기본 추천
  - (나) Bootstrap 5로 전면 교체: 마크업·CSS 변경이 커서 "화면이 원본과 같다"를 지키기 어렵다. 리스크 큼.
- 어느 쪽이든 1단계의 ☰ 브라우저 테스트와 스크린샷 대조를 통과해야 한다. 템플릿에서 jQuery를 쓰는 다른 곳이 있는지 `Grep`으로 먼저 전수 확인한다.

### 3.3 마이그레이션·데이터 보존

- 새 마이그레이션 생성 시: `makemigrations --check`로 의도한 변경만 생겼는지 확인. 기존 마이그레이션 파일은 수정하지 않는다(새 파일 추가만).
- **골든 DB 복사본**에 `migrate`를 적용해 성공하는지 확인하고, `golden/counts.json` 과 대조(페이지 수·이미지 수·타입별 수 동일).
- 데이터가 바뀌는(손실 가능) 마이그레이션이 필요하면 멈추고 사용자에게 보고.

### 3.4 검증

- [ ] 설치된 판 목록: Python 3.12.x, 목표 Wagtail, Django 6.x (`pip list` 출력을 보고서에 첨부)
- [ ] `python manage.py check` 경고 0건(또는 남은 경고 목록과 사유)
- [ ] `pytest -q` 전부 통과, `tests/`와 `tests/golden/` 에 변경 없음: `git diff baseline -- tests golden` 이 **비어 있어야 한다**
- [ ] 골든 DB 복사본 마이그레이션 후 페이지·이미지 수가 `counts.json`과 일치
- [ ] ☰ 메뉴 브라우저 테스트와 화면 대조 통과
- [ ] `pip-audit`(또는 `uv pip audit` 계열)로 알려진 취약점 건수 확인 — request.md 기준(100건 초과, Pillow 절반)에서 얼마나 줄었는지 숫자로 보고. 0이 아니면 남은 항목과 사유 기록.

---

## 4. 막혔을 때 — 중단 조건과 단계적 승급 (롤백)

### 4.1 중단 조건

- 같은 실패에 3회 연속 수정 실패.
- 목표 판이 PyPI에 없거나 필수 의존성이 목표 판과 호환되지 않아 대안 결정이 필요.
- 골든(기대값)을 바꾸지 않고는 통과할 수 없다고 판단되는 경우(= 의도된 비호환일 수 있음) → **사용자에게 보고하고 결정을 받는다.**
- 데이터 손실 가능 마이그레이션.

### 4.2 돌아가는 법

- 코드: `git switch main` 또는 `git reset`은 사용자 승인 후. 기준점은 태그 `baseline`.
- DB: `golden/db.sqlite3`(읽기 전용 원본)에서 다시 복사.
- **판을 나눠 올리기**(한 번에 안 될 때): 각 단계가 끝날 때마다 "전체 테스트 통과 + 커밋"을 만족해야 다음으로 간다.

  | 구간 | 예시 목표 | 주의 |
  |:---|:---|:---|
  | S0 | 2.16 + Django 4.2 LTS | `wagtail.core` import는 아직 유효 |
  | S1 | Wagtail 5.2 LTS (Django 4.2/5.0) | `wagtail.core`→`wagtail` 이전, modeladmin 대체 |
  | S2 | Wagtail 6.x/7.x | StreamField·검색 API 변화 |
  | S3 | 목표(8.1, Django 6) | Python 3.12에서 최종 확인 |

  *구간의 실제 판은 PyPI의 릴리스·호환표를 확인해 확정한다. 위 표는 예시다.*

---

## 5. 3단계 — 마무리

1. `/simplify` — 승급 중 생긴 임시 코드·불필요한 호환 코드 정리 (**승급과 무관한 기존 코드는 건드리지 않는다**, AGENTS.md §3).
2. `/code-review high` — 변경 diff 점검.
3. `/security-review` — 최종 의존성·설정 점검. 보고 항목: 남은 취약점, 하드코딩 비밀값(`SECRET_KEY`, Maps 키)과 `DEBUG=True`/`ALLOWED_HOSTS` 설정에 대한 권고(변경은 사용자 승인 후).
4. **화면 대조**: 원본(legacy 환경)과 승급본을 같은 데이터로 띄워 주요 화면 캡처 비교(사람이 확인할 수 있게 `notes/` 아래에 비교 이미지 또는 목록 저장).
5. 정리된 커밋 이력 확인(`git log`), 작업 트리 깨끗한지(`git status`).
6. 최종 보고서 `notes/report.md`: 완료 조건 4개를 각각 증거(명령 출력 요약)와 함께, 바뀐 파일 요약, 남은 위험·후속 과제.
7. 푸시·PR은 **사용자 승인 후** (`/ship`은 사용자가 입력).

### 완료 조건 대응표 (request.md)

| 완료 조건 | 증거 | 확인 명령 |
|:---|:---|:---|
| Wagtail 8.1 · Django 6 · Python 3.12 | 설치된 판 목록 | `python --version`, `uv pip list \| grep -iE "wagtail\|django"` |
| 유저 기능 그대로 | 테스트 전부 통과 + 화면 같음 | `pytest -q`, 화면 대조 |
| API·DB 그대로 | 같은 테스트 + 수 | `pytest tests/test_api.py tests/test_data.py`, `golden/counts.json` 대조 |
| 기준점·결과 커밋 | 로그·상태 | `git log --oneline --decorate`, `git status` |

---

## 6. 서브에이전트 운용 안내

### 6.1 역할 분담

| 단계 | 에이전트 | 병렬 | 비고 |
|:---|:---|:---|:---|
| 0 | 메인 1개 | 아니오 | 환경·골든 DB를 만드는 순차 작업 |
| 1-인프라 | 1개 | 아니오 | `conftest.py` 가 완성되어야 다음으로 진행 |
| 1-테스트 A~I | 영역별 1개 (최대 9) | **예** | 파일이 겹치지 않음. 골든 캡처는 서로 다른 파일명 사용 |
| 1-검증 | 메인 | 아니오 | 변이 확인은 한 번에 하나씩(공유 작업 트리를 건드리므로 병렬 금지) |
| 2 | 1개(수정 루프) | 아니오 | 같은 파일을 여러 에이전트가 동시에 고치면 충돌. 영역별 병렬이 필요하면 `isolation: worktree` 사용 후 메인이 병합 |
| 3 | 리뷰 계열 병렬 가능 | 예 | 읽기 전용 리뷰라면 병렬 |

### 6.2 서브에이전트에게 주는 브리프 템플릿

```
목표: <한 문장 — 예: tests/test_breads.py 를 작성한다 (plan.md §2.2-C)>
읽을 것: notes/request.md, notes/plan.md 의 §0(불변 규칙)과 자기 단계 절, AGENTS.md
환경: legacy 환경(Python 3.10, Wagtail 2.16)에서만 작업. 활성화 명령: <명령>
쓸 수 있는 파일: <파일 목록>  /  읽기만: tests/conftest.py, golden/*
금지: 골든 DB 수정, 다른 영역 파일 수정, 기대값을 코드 해석으로 추측해 작성
완료 보고에 포함: 만든 파일, 실행한 pytest 명령과 결과 요약, 캡처한 골든 위치,
                  현재 사이트에서 발견한 이상한 동작(고치지 말고 그대로 고정했다는 표시 포함)
```

### 6.3 보고 형식 (모든 단계 공통)

- 한 일 / 증거(명령과 결과 요약) / 안 한 일과 이유 / 사용자 결정이 필요한 것 순서로 짧게.
- 실패나 건너뜀은 숨기지 않고 그대로 쓴다.

---

## 7. 위험과 대응

| 위험 | 가능성 | 대응 |
|:---|:---|:---|
| 목표 판 이름·호환 범위가 요구서와 다르다 | 중 | §0.4 — 2단계 시작 전에 확인, 불일치는 사용자 결정 |
| 2.16 → 목표 판 점프가 커서 한 번에 안 된다 | 높음 | §4.2 — 단계적 승급, 구간마다 전체 통과 + 커밋 |
| 시간 의존(매장 영업 상태)·정렬 비결정으로 테스트가 흔들림 | 중 | 시각 고정, 정렬 키 명시, 3회 연속 통과 확인 |
| API 값에 날짜·절대 URL이 섞여 골든 비교가 불안정 | 중 | 정규화 규칙을 코드와 문서에 명시(값을 지우는 것이 아니라 형식만 치환) |
| 테스트가 느슨해 승급 결함을 못 잡는다 | 중 | 변이 확인(§2.4-2) |
| 3.12에서 설치 불가한 운영용 의존성(`uwsgi`, `psycopg2`, `boto3==1.9` 등) | 높음 | 개발·테스트 경로 우선, 운영 의존성은 목록 보고 후 사용자 승인 |
| 마이그레이션이 데이터를 바꾼다 | 낮음~중 | 골든 DB 복사본에서 검증, 수 대조, 손실 가능 시 중단 |
| 하드코딩 비밀값·`DEBUG=True` | 알려짐 | 이번 범위 밖. 최종 보고에서 권고만 |
