# 2단계 — 일괄 승급 (진행 중 — 사용자 요청으로 2026-12-10 중단·커밋)

계획: `notes/plan.md` §3. 앞 단계: `notes/step-1-lock-features.md`. 브랜치 `modernize/upgrade` (기준점 태그 `baseline` = 커밋 `4e86c4b`).
중단 시점의 상태를 커밋·푸시했다(브랜치 `modernize/upgrade`).



#
#
 
0
.
 
중
단
 
시
점
의
 
상
태
 
(
이
 
절
을
 
먼
저
 
읽
을
 
것
)


-
 
사
용
자
가
 
E
1
·
E
2
·
E
3
을
 
모
두
 
승
인
했
고
(
2
0
2
6
-
1
2
-
1
0
)
,
 
골
든
·
테
스
트
 
코
드
에
 
반
영
했
다
(
아
래
 
§
6
)
.


-
 
*
*
승
인
 
반
영
 
후
의
 
전
체
 
3
회
 
연
속
 
실
행
은
 
끝
내
지
 
못
했
다
.
*
*
 
사
용
자
가
 
중
단
을
 
요
청
해
 
실
행
 
중
이
던
 
테
스
트
를
 
종
료
했
다
.
 
따
라
서
 
"
6
5
1
개
 
전
부
 
통
과
"
는
 
*
*
아
직
 
확
인
되
지
 
않
았
다
.
*
*


 
 
-
 
확
인
된
 
것
:
 
반
영
 
전
 
6
3
2
 
통
과
·
1
9
 
실
패
(
§
3
.
2
)
,
 
그
 
1
9
건
이
 
전
부
 
E
1
~
E
3
으
로
 
설
명
된
다
는
 
규
명
(
§
3
.
3
)
,
 
반
영
 
후
 
골
든
이
 
새
 
응
답
과
 
같
은
 
형
태
로
 
바
뀐
 
것
(
§
6
의
 
스
크
립
트
가
 
단
언
으
로
 
확
인
)
.


 
 
-
 
확
인
 
안
 
된
 
것
:
 
반
영
 
후
 
`
p
y
t
e
s
t
 
-
q
`
 
전
체
 
결
과
.


-
 
다
음
에
 
할
 
일
:
 
`
.
v
e
n
v
3
1
2
/
S
c
r
i
p
t
s
/
p
y
t
h
o
n
.
e
x
e
 
-
m
 
p
y
t
e
s
t
 
-
q
 
-
p
 
n
o
:
w
a
r
n
i
n
g
s
`
 
(
`
P
Y
T
H
O
N
I
O
E
N
C
O
D
I
N
G
=
u
t
f
-
8
`
)
를
 
3
회
 
연
속
 
돌
려
 
6
5
1
 
p
a
s
s
e
d
를
 
확
인
한
다
.
 
실
패
가
 
있
으
면
 
§
6
 
변
경
의
 
부
작
용
인
지
 
먼
저
 
본
다
.


## 1. 목표 판 확정 (PyPI 확인, 2026-12-10)
| 항목 | 요청서 | 실제 설치 | 비고 |
|:---|:---|:---|:---|
| Python | 3.12 | 3.12.10 | `.venv312` (`uv venv --python 3.12`) |
| Wagtail | 8.1 | **8.1.1** | PyPI 최신(2026-12-07). `Requires-Python >=3.11`, `Django>=5.2` |
| Django | 6 | **6.0.11** | 6.1.4가 최신이지만 6.0으로 고정(아래 결정 2) |
| Pillow | — | 13.0.0 | 원본은 9.5.0. Wagtail 2.16의 `<10` 제약이 사라져 3.12용 wheel을 쓸 수 있다 |
| 기타 | | modelsearch 1.3.2, django-taggit 6.1.0, django-modelcluster 6.5.1, django-treebeard 5.3.1, djangorestframework 3.18.3, django-filter 26.2, django-debug-toolbar 9.0.0, beautifulsoup4 4.15.0, willow 1.12.0 | `requirements/base.txt`: `Django>=6.0,<6.1`, `wagtail>=8.1,<8.2`, `django-debug-toolbar>=5.0`, `django-dotenv>=1.4.1` |

## 2. 결정 기록
| # | 날짜 | 결정 | 결정자 | 내용·이유 |
|:---|:---|:---|:---|:---|
| 1 | 2026-12-10 | 목표 판을 Wagtail 8.1.1 · Python 3.12로 확정 | 메인 | 요청서와 일치(PyPI 실존 확인) |
| 2 | 2026-12-10 | Django는 6.0.x로 고정(`<6.1`) | 메인 | Django 6.1은 "모델 이름 변경 시 권한 이름도 변경" 기능을 새로 넣었는데, 옛 DB에서 올라올 때 Wagtail의 `PageRevision`→`Revision` 마이그레이션과 충돌한다(`RuntimeError: 4 permission rename conflict(s)`). 6.0.11에서는 2.16 DB가 8.1까지 오류 없이 마이그레이션된다. 요청서의 "Django 6"에 해당. 6.1 지원은 후속 과제 |
| 3 | 2026-12-10 | `wagtailfontawesome` 제거, Font Awesome 4.7 CSS·폰트를 `bakerydemo/static/fontawesome/`로 옮김 | 메인 | 패키지(2020, v1.2.1)가 Wagtail 8과 호환되지 않는다(`pkg_resources`, 삭제된 `wagtail.core`). 푸터·빵 부스러기 아이콘이 이 CSS에 기대므로 화면을 같게 지키려고 같은 파일을 프로젝트에 둔다. 패키지에 들어 있던 파일을 그대로 복사했다(라이선스: 폰트 SIL OFL, CSS MIT). 관리자 화면의 FA 아이콘(블록 아이콘)은 Wagtail 내장 아이콘으로 바꿨다 |
| 4 | 2026-12-10 | `modeladmin` → `SnippetViewSet`/`SnippetViewSetGroup` | 메인 | `wagtail.contrib.modeladmin`이 제거됐다. 메뉴 그룹(Bread Categories, Bakery Misc)을 같은 구성으로 옮겼다. 5개 모델의 `@register_snippet` 데코레이터는 그룹 등록과 겹치므로 뺐다(관리자 화면 전용, 사용자 화면 무관) |
| 5 | 2026-12-10 | 기존 마이그레이션 파일은 `wagtail.core.` → `wagtail.` import 경로만 바꾼다 | 메인 | `wagtail.core` 패키지가 없어져 기존 마이그레이션이 import 단계에서 실패한다. 8개 파일, 경로 문자열 치환만. 새 마이그레이션 4개 추가(`base.0007`, `blog.0004`, `breads.0004`, `locations.0005`: StreamField JSON 전환, 이메일 필드 등) |
| 6 | 2026-12-10 | 앱 코드의 `find/` 리다이렉트 보정 | 메인 | Wagtail 8은 `/api/v2/pages/find/?html_path=/`의 `Location`을 `.../60/?`(끝에 빈 `?`)로 낸다. 외부 연동 응답이 달라지므로 `bakerydemo/api.py`에서 끝의 `?`를 떼어 이전 값과 같게 맞췄다 |
| 7 | 2026-12-10 | ☰ 메뉴 JS는 최소안: 순수 JS `menu.js`, Bootstrap 3 CSS 유지 | 사용자 | jQuery 1.12.4와 bootstrap.js 3.3.7을 제거. 이 사이트가 쓰던 동작은 collapse(☰)와 dropdown 토글뿐이어서 이 둘만 구현(`bakerydemo/static/js/menu.js`, 약 50줄). `html5shiv`/`respond`는 IE9 이하 조건부 주석 안이라 건드리지 않았다 |
| 8 | 2026-12-10 | 테스트의 **import 경로만** 호환 처리 (예외) | 메인 | `wagtail.core.models`를 직접 가져오던 3곳(`tests/test_infra.py`, `tests/test_menu.py`, `tests/capture/menu.py`)을 `try: from wagtail.models ... except ImportError: from wagtail.core.models ...`로 바꿨다. 기대값은 건드리지 않았다 |
| 9 | 2026-12-10 | 테스트 **인프라** 보정 (예외) | 메인 | ① `bakery_server`가 `django_db_setup`을 요구해 서버를 띄우기 전에 복사본에 migrate를 보장한다. 브라우저 테스트만 따로 돌리면 서버가 옛 스키마를 읽고 500을 내던 결함이었다(전체 실행에서는 다른 테스트가 먼저 migrate해서 가려져 있었다). ② 이미지 API 검색의 순위 완화(아래 3.2): 이미 승인된 "순위 변화는 받아들인다" 결정의 범위 안 |
| 10 | 2026-12-10 | `WAGTAILADMIN_BASE_URL` | 메인 | 설정 이름이 `BASE_URL`에서 바뀌어 dev·production 설정을 고쳤다(`manage.py check` 경고 제거) |

## 3. 테스트 결과

### 3.1 새 환경(`.venv312`)에서 전체 실행 — 첫 실행
651개 중 **628 통과, 23 실패** (이식과 JS 교체 전 상태, `pytest -q`, 약 93초).

### 3.2 현재 상태 (이식 + JS 교체 + `find` 보정 + 이미지 API 순위 완화 후)
| 영역 | 상태 | 비고 |
|:---|:---|:---|
| 인프라 3 | 통과 | |
| 메뉴 57 | **통과** | 새 `menu.js`로 ☰ 열기·닫기·`aria-expanded`·폭 767/768 경계 포함 |
| 데이터 42 | 통과 | 앱 라벨 무시(D3) 비교로 통과 |
| 빵 39, 매장 24 | 통과 | |
| 블로그 38 | 통과 | |
| 화면 81 | 79 통과, **2 실패** | `search-desktop`, `search-mobile` (검색 결과가 달라서, 아래 A) |
| 문의 21 | 20 통과, **1 실패** | 이메일 입력칸 `maxlength` (아래 C) |
| 검색 43 | 35 통과, **8 실패** | 아래 A |
| API 303 | 295 통과, **8 실패** | 7건 검색 오탐 (아래 A), 1건 `order=title,id` (아래 B) |
| **합계 651** | **632 통과, 19 실패** | 실패 19건은 모두 아래 A·B·C. 코드로는 풀 수 없고 기대값 변경이 필요 |

브라우저 테스트만 따로: 44개 중 42 통과(실패 2는 위 화면 검색 2건).

### 3.3 실패 19건의 원인 (모두 규명했다)
**A. 옛 검색 엔진의 오탐이 골든에 박혀 있다 (17건: 검색 8 + API 7 + 화면 2)**
- 옛 Wagtail 2.16의 DB 검색은 결과를 **객체 번호(pk)만으로** 대조했다. 다른 종류의 객체와 번호가 같으면 엉뚱한 페이지가 결과에 끼어들었다.
- 구체적으로 골든(옛 사이트의 실제 출력)에 이런 오탐이 있다.
  | 검색어 | 옛 결과에만 있던 것 | 왜 나왔나 |
  |:---|:---|:---|
  | bread (대소문자·따옴표·`*` 변형 포함) | **Bagel** (빵 페이지 39) | 이미지 39번 "Rye Bread"가 걸렸고 번호가 같아서 |
  | soda, baking | **Bammy** (빵 페이지 42) | 이미지 42번 "Baking Soda"가 걸렸고 번호가 같아서 |
- 확인 방법: 옛 판에서 같은 질의를 실행해 SQL을 봤다(`MATCH '{title body} : ("bread")'`, 콘텐츠 타입 제한 없음). 옛 색인의 FTS 적중 번호에 Bagel의 빵 항목(55번)은 없고, 이미지 항목(29번, object_id 39)만 있다. Bagel의 빵 색인 본문은 비어 있다(제목 "Bagel"뿐). 새 엔진은 같은 데이터로 색인을 다시 만들어도 Bagel·Bammy를 돌려주지 않는다(= 번호 충돌이 없는 올바른 동작).
- 새 엔진 결과는 "bread" → 빵 1(Black bread) + 글 4 = 5건(옛 6건). 글·매장 결과, 이미지 검색 집합은 옛과 같다. 순위 순서 차이는 이미 승인된 완화로 처리된다.
- **영향 받는 테스트:** `test_search.py` 8개(`bread`, `soda`, `baking`, `BREAD`, `Bread`, `"bread"`, `bread*`, 결과 링크), `test_api.py` 7개(`?search=bread…` 변형들), `test_visual.py` 2개(search-desktop/mobile 스크린샷에 Bagel·Bammy 항목이 보임).

**B. API 입력 하나가 이제 받아들여진다 (1건)**
- `GET /api/v2/pages/?order=title,id`: 옛 판은 400(여러 필드 정렬 미지원), Wagtail 8은 200(여러 필드 정렬 지원). 옛 판에서 되던 요청은 모두 그대로 되므로 기존 외부 연동에는 영향이 없다(상위 호환).

**C. 새 Django가 이메일 입력칸에 속성을 붙인다 (1건)**
- 문의 폼의 "Your Email" 입력칸에 `maxlength="320"`이 붙는다(옛 Django는 없음). 눈에 보이는 변화는 없고 입력 길이 제한(이메일 최대 길이)만 생긴다. `tests/test_contact.py::test_get_form_fields_labels_required_kind_choices`가 이 속성값(`None`)을 단언한다.

### 3.4 취약점 (pip-audit, 같은 명령 `python -m pip_audit -l`)
| | 옛 환경(0단계 기준선) | 새 환경(`.venv312`) |
|:---|--:|--:|
| 합계 | 184 (테스트 도구 `filelock` 44 포함) | **0** |
| Pillow | 71 | 0 |
| Wagtail | 37 | 0 |
| Django | 19 | 0 |
| 그 외 | 57 | 0 |

### 3.5 그 밖의 점검
- `manage.py check`: 이슈 0건.
- `makemigrations --check`: 변경 없음.
- 마이그레이션: 골든 DB 복사본에서 2.16 → 8.1 오류 없이 적용(Django 6.0 기준). 페이지·이미지 수는 data 테스트(통과)가 보증한다.
- 앱 코드 변경 규모: 수정 30개 파일, 삭제 2개(jQuery, bootstrap.js), 신규(menu.js, FA 정적 파일, 마이그레이션 4개).

## 4. 열린 결정 — 사용자 확인이 필요하다
2단계 불변 규칙("테스트와 기대값은 고치지 않는다")과 충돌하는 실패 19건이다. 코드로 풀 수 없다(A는 오탐을 일부러 재현해야 하고, B·C는 프레임워크 동작이다). 사용자가 승인하면 해당 기대값만, 아래 방식으로 고친다.

| # | 대상 | 제안 | 고치는 방법 |
|:---|:---|:---|:---|
| E1 | A. 검색 오탐 17건(검색 8 + API 7 + 화면 2) | **받아들인다.** 오탐 제거는 요청서의 "검색하면 맞는 글·빵·매장이 나온다"에 부합한다 | 골든에서 Bagel·Bammy(오탐)를 빼고 건수·`total_count`를 맞춘다. 화면 2장은 새 화면으로 다시 캡처하되, 기존 골든과의 차이가 Bagel/Bammy 항목 한 줄뿐인지 확인한다 |
| E2 | B. `order=title,id` 1건 | **받아들인다.** 상위 호환이다 | 골든의 400을 200(새 응답)으로 바꾼다 |
| E3 | C. 이메일 `maxlength` 1건 | **받아들인다.** 시각적 변화 없음 | 골든의 `maxlength: None`을 `"320"`으로 바꾼다 |

## 5. 남은 2단계 작업 (승인 후)
1. E1~E3 반영 후 전체 3회 연속 통과 확인, `git diff baseline -- tests golden`이 승인한 변경과 import 경로·인프라 보정(결정 8·9)만 보여야 함을 확인.
2. `requirements/production.txt` 현대화(`psycopg2`, `uwsgi`, `boto3==1.9`, `elasticsearch==5.5.3` 등 3.12에서 설치 불가한 낡은 핀. 개발·테스트 경로는 영향 없음 — 목록 보고 후 사용자 승인)와 `runtime.txt`, `Dockerfile`, `.travis.yml`, `.gitpod.*`의 Python 버전 표기.
3. 변이 확인 재실행(새 환경에서도 테스트가 잡는지), `/code-review`, `/security-review`.
4. 커밋(사용자 승인 후).

## 6. 승인된 기대값 변경 (E1~E3, 사용자 승인 2026-12-10)
승인한 항목만 바꿨다. 방식은 "옛 골든에서 승인한 항목만 빼고, 나머지가 새 응답과 같은지 단언"이다.

| 대상 | 바꾼 파일 | 내용 |
|:---|:---|:---|
| E1 화면 검색 오탐 | `tests/golden/search_queries.json` | `bread`·`BREAD`·`Bread`·`"bread"`·`bread*`에서 **Bagel**, `soda`·`baking`에서 **Bammy** 항목과 `col_text`의 해당 부분을 뺌 (검색어 7건) |
| E1 API 검색 오탐 | `tests/golden/api_pages_filters.json` | `?search=bread…` 변형에서 Bagel(id 39)을 빼고 `total_count`를 1 줄임. 단 `limit=2`·`limit=2&offset=2` 두 건은 창(window) 안 항목이 바뀌므로 새 응답으로 다시 잡음(순위는 승인된 완화로 단언하지 않고 건수·키 형태·`total_count`만 본다) |
| E1 화면 스크린샷 | `tests/golden/visual_screens/search-desktop.png`, `search-mobile.png` | 새 환경에서 다시 촬영. 나머지 22장은 새 환경에서도 찍어 비교했다: 16장은 화소까지 동일, 6장(blog_post, bread, location 데스크톱·모바일)은 이미지 썸네일의 미세한 차이라 허용 오차 안이며 **교체하지 않았다** |
| E2 | `tests/golden/api_errors.json` | `GET /api/v2/pages/?order=title,id`: 400 → 200과 새 응답 본문 |
| E3 | `tests/golden/contact_form.json` | 이메일 필드 `maxlength`: `null` → `"320"` |

### 6.1 기준점 대비 테스트·골든 변경 전체 (`git diff baseline -- tests golden`)
| 파일 | 성격 |
|:---|:---|
| `tests/golden/{search_queries,api_pages_filters,api_errors,contact_form}.json`, `visual_screens/search-{desktop,mobile}.png` | 위 E1~E3 (승인) |
| `tests/test_api.py` | 이미지 API 검색의 순위 완화(이미 승인된 "순위 변화는 받아들인다"의 범위) |
| `tests/test_infra.py`, `tests/test_menu.py`, `tests/capture/menu.py` | `wagtail.core.models` import 경로 호환 처리만 (결정 8) |
| `tests/conftest.py` | `bakery_server`가 migrate를 보장 (결정 9, 인프라 결함 수정) |

### 6.2 재현용 메모
- 골든 변경 스크립트(저장소 밖 임시 파일)는 위 표의 규칙을 그대로 구현했다. 같은 변경을 다시 만들려면 §6 표를 따른다.
- 새 환경에서 캡처 스크립트를 돌릴 때는 DB 복사본에 `migrate`를 먼저 해야 한다(`tests.capture.visual`은 migrate 없이 서버를 띄워 "서버 무응답"이 난다). 이번에는 저장소 밖 래퍼(`migrate` 후 `visual.main()`)로 처리했다. 저장소의 캡처 스크립트는 고치지 않았다.

## 7. 이 커밋에 포함되지 않은 것 / 남은 작업
1. 반영 후 전체 3회 연속 통과 확인 (§0).
2. `requirements/production.txt`(`psycopg2`, `uwsgi`, `boto3==1.9`, `elasticsearch==5.5.3` 등 낡은 핀)와 `runtime.txt`, `Dockerfile`, `.travis.yml`, `.gitpod.*`의 Python 버전 표기. 손대지 않았다.
3. 변이 확인 재실행, `/code-review`, `/security-review`, 3단계.
4. media 디렉터리에 쌓인 렌디션 정리 여부(D8), 화·목 영업 상태(D7)는 여전히 결정 대기/제안 유지.
