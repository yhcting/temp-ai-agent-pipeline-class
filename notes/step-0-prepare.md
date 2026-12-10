# 0단계 — 준비 (완료 2026-12-10)

계획: `notes/plan.md` §1. 다음 단계: `notes/step-1-*.md`(기능 고정).

## 1. 결과 요약
| 항목 | 결과 |
|:---|:---|
| Python 3.12 | 있음: 3.12.10 (`uv python find 3.12` → Microsoft Store 판 경로). 2단계에서 `uv venv --python 3.12 .venv312`. 문제가 있으면 `uv python install 3.12` |
| legacy 환경 | `.venv` = Python 3.10.22, Django 4.0.10, Wagtail 2.16.3, Pillow 9.5.0, setuptools 81.0.0, beautifulsoup4 4.9.3 (원본 판 그대로, 테스트 도구 설치 후에도 불변 확인) |
| 골든 DB | `golden/db.sqlite3` (읽기 전용), SHA-256 `f10d8c511c6546a6291c0f0050516f1e4585a7c508c8d8073b78231bde29fcf4`, 원본 `bakerydemodb`와 일치. 미적용 마이그레이션 0개 |
| 수치 | `golden/counts.json` (아래 표) |
| 취약점 기준선 | `golden/pip-audit-baseline.json` (아래) |
| 문서 | `CLAUDE.md` 작성, 이 파일 |

### 현재 사이트 수치 (`golden/counts.json`)
- 페이지 31 (전부 live; Root 포함), 이미지 37, 문서 0, 태그 13
- 타입별: HomePage 1, BlogIndexPage 1, **BlogPage 6**, BreadsIndexPage 1, **BreadPage 11**, LocationsIndexPage 1, **LocationPage 6**, GalleryPage 1, StandardPage 1, FormPage 1, Root(wagtailcore.Page) 1
- 페이지 트리(전체 경로·제목)는 `counts.json`의 `page_tree`. 주요 URL: `/`(=/home/), `/blog/`, `/breads/`, `/locations/`, `/gallery/`, `/about/`, `/contact-us/`, `/search/?query=`, `/api/v2/{pages,images,documents}/`, `/sitemap.xml`

### 취약점 기준선 (pip-audit, 2026-12-10)
- 합계 184건: pillow 71, filelock 44, wagtail 37, django 19, djangorestframework 7, setuptools 3, soupsieve 3
- `filelock`은 이번에 설치한 테스트 도구의 간접 의존성이다. 앱 의존성만 세면 140건이고 Pillow가 그 절반(71)으로 request.md의 서술(100건 초과, 절반이 Pillow)과 맞는다.
- 2단계 검증에서 같은 명령으로 다시 세어 비교한다: `.venv312` 에서 `python -m pip_audit -l`.

## 2. 설치한 도구 (`requirements/test.txt`, legacy 환경에 설치)
pytest 9.2.0, pytest-django 4.14.0, pytest-playwright 0.10.0 (playwright 1.65.3), freezegun 1.5.5, pip-audit 2.10.1. Chromium 159(headless shell 포함)는 `playwright install chromium`으로 설치했고 위치는 `%LOCALAPPDATA%\ms-playwright`.
- 앱 핵심 판(Django/Wagtail/Pillow/bs4)이 설치 전후 동일함을 `uv pip list`로 확인했다.
- 목표 환경(3.12)에서도 같은 `requirements/test.txt`가 설치되어야 한다. 이는 2단계에서 확인한다.

## 3. 검증 결과 (테스트 종류와 결과)
이 단계에는 앱 테스트가 없다(저장소에 테스트 0개). 아래는 환경 점검이다.

| 종류 | 방법 | 결과 |
|:---|:---|:---|
| 환경 점검 | `manage.py check` | 이슈 0건 (경고: `.env` 없음, `pkg_resources` deprecation — 모두 무해) |
| 마이그레이션 상태 | `manage.py showmigrations` | 미적용 0개 |
| 데이터 무결성 | sha256 비교 | 골든과 원본 일치 |
| 스모크(HTTP) | `runserver 8011`에서 curl | `/`, `/blog/`, `/breads/`, `/locations/`, `/about/`, `/gallery/`, `/contact-us/`, `/search/?query=bread`, `/api/v2/pages/`, `/api/v2/images/`, `/api/v2/documents/`, `/sitemap.xml` 모두 **200** (`/about-us/` 는 404 — 올바른 주소는 `/about/`) |
| 도구 점검 | `pytest --version`, Playwright로 Chromium 기동 + 375px 뷰포트 페이지 생성 | 정상 (pytest 9.2.0, chromium 159.0.8154.6) |
| 취약점 | `pip_audit -l` | 184건 (기준선) |

서버는 확인 후 종료했다(8011 포트 리스닝 0).

## 4. 1단계 작업자가 알아야 할 사실 (발견한 것)
1. **API의 절대 URL이 DB 값에 묶여 있다.** 요청 호스트가 `127.0.0.1:8011`이어도 `/api/v2/pages/` 응답의 `detail_url`·`html_url`은 `http://127.0.0.1:8000/...`이다(Wagtail Site 레코드의 호스트명). 골든 비교 시 이 값은 "환경에 따라 바뀌는 값"이 아니라 DB 값이므로 정규화 대상이 아니다. 테스트 클라이언트로 돌릴 때 동일하게 나오는지 먼저 확인할 것.
2. API `total_count`가 30이다(페이지 31개에서 Root 제외).
3. 검색 백엔드는 dev 설정에서 `wagtail.search.backends.database`(Elasticsearch 아님). Elasticsearch는 production 설정에서 환경변수가 있을 때만 쓴다.
4. 기본 설정 모듈은 `bakerydemo.settings.dev`(`manage.py`가 지정). 이메일은 콘솔 백엔드.
5. DB는 SQLite, 경로 `BASE_DIR/bakerydemodb` (`settings/base.py`). 테스트가 골든을 쓰지 않으려면 `DATABASES['default']['NAME']`을 복사본으로 바꿔야 한다. 이미지 파일은 `bakerydemo/media/`(git 무시)에 있고 `bakerydemo/base/fixtures/media/`에 원본이 있다. 이미지를 렌더링하는 페이지 테스트는 media 디렉터리가 필요하다.
6. Windows 콘솔이 cp949라서 비ASCII(예: "Höfn") 출력 시 `UnicodeEncodeError`가 난다. `PYTHONIOENCODING=utf-8`을 붙이고 파일은 `encoding="utf-8"`로 읽고 쓴다.
7. 도커가 없다. 컨테이너 관련 설정(Dockerfile 등)은 실행 검증 불가 — 문서상 버전 표기만 맞춘다.
8. `.venv`는 pip이 없는 uv 환경이다. 설치는 `uv pip install --python .venv/Scripts/python.exe ...`.
9. 작업 트리에서 아직 커밋되지 않은 것: `AGENTS.md`, `notes/`, `golden/`, `requirements/test.txt`, `CLAUDE.md`. 1단계 완료 시 기준점 커밋에 함께 넣는다(사용자 승인 후).

## 5. 결정 기록
| 날짜 | 결정 | 결정자 | 내용·이유 |
|:---|:---|:---|:---|
| 2026-12-10 | `golden/`를 git에 포함한다 | 사용자 | 재현성. 커밋 `d0c9b42`에 DB(1.2MB)·`counts.json`·`pip-audit-baseline.json` 포함. `.gitattributes`에 `*.sqlite3 binary` 추가, 커밋된 DB의 해시가 원본과 같음을 확인 |

## 6. 열린 질문
- 목표 판 "Wagtail 8.1 · Django 6"의 실제 존재·호환 확인은 2단계 시작 시.
