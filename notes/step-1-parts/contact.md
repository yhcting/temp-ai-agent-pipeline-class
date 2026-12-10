# 1단계 영역 "contact" (문의) 기록

request.md: "문의: 문의를 보내면 감사 화면이 뜬다"

## 1. 만든 파일
- `tests/test_contact.py` (테스트 21개)
- `tests/capture/contact.py` (캡처 스크립트), `tests/capture/contact_extract.py` (HTML에서 사용자가 보는 것만 뽑는 함수; 캡처와 테스트가 같이 씀)
- `tests/golden/contact_form.json`, `contact_submit.json`, `contact_invalid.json`, `contact_csrf.json`
- (data 영역 골든 `data_site.json` 의 시드 제출 1건을 `test_existing_seed_submission_is_still_there` 가 읽는다)

## 2. 테스트 수와 결과
| 종류 | 개수 |
|:---|:---|
| 데이터/HTTP(client) | 20 (그중 잘못된 입력 POST는 케이스 10개로 파라미터화) |
| 브라우저(Playwright, bakery_server) | 1 |

`pytest tests/test_contact.py tests/test_data.py tests/test_infra.py` 3회 연속: 66 passed / 66 passed / 66 passed (각 약 9초). 골든 DB 해시 불변.

## 3. 골든 위치와 캡처
`tests/golden/contact_*.json`. `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m tests.capture.contact` (저장소 루트). 현재 사이트에 실제로 GET/POST 해서 얻은 값이고, 환경 정보(`env`)가 들어 있다. 캡처의 제출은 골든 DB 임시 복사본에서만 일어난다.

## 4. 각 테스트가 어떤 변경이면 실패하는가
- `test_get_shows_contact_page_with_title_and_intro`: 문의 페이지가 404/500이 되거나 제목·안내 문단 문구가 바뀌면.
- `test_get_form_fields_labels_required_kind_choices`: 필드 추가/삭제/순서 변경, 라벨·필수 표시(*)·종류(text/email/select/textarea)·선택지(Comment/Question/Feedback)·도움말·이메일 기본값(you@example.com)·maxlength가 바뀌면. (Wagtail form builder가 필드를 다르게 만들거나 템플릿이 필드를 빠뜨려도 실패.)
- `test_get_form_posts_back_to_same_page_with_submit_button`: 폼의 action/method가 바뀌거나 제출 단추가 사라지면.
- `test_valid_post_shows_thank_you_screen`: 유효 제출 후 감사 문구(thank_you_text)가 안 보이거나 폼이 계속 보이거나 최종 응답이 200이 아니면. (리다이렉트 followed 허용.)
- `test_valid_post_saves_exactly_one_submission`: 제출 기록이 0건/2건이 되거나 저장 값(유니코드·줄바꿈·특수문자 포함)이 달라지거나 연결 페이지가 달라지거나 submit_time이 요청 시각 범위를 벗어나면.
- `test_valid_post_ignores_unknown_fields`: 폼에 없는 입력까지 저장되면.
- `test_valid_post_sends_notification_email`: 메일이 안 가거나 2통이 되거나 제목/보내는이/받는이/본문(라벨: 값 줄 형식)/형식이 바뀌면.
- `test_existing_seed_submission_is_still_there`: 시드 문의 1건의 값이 사라지거나 바뀌면.
- `test_invalid_post_is_rejected_without_saving[10]`: 필수 누락(5개 각각)·빈 제출·형식 오류 이메일·선택지에 없는 purpose·255자 초과 제목·공백뿐인 본문 중 하나라도 저장되거나 메일이 가거나 감사 화면이 뜨거나 오류 문구/남은 입력값이 달라지면.
- `test_invalid_post_shows_error_message_for_subject_only`: 위 오류 문구 골든을 읽어 현재 동작(제목 칸만 오류 문구)을 고정.
- `test_post_with_csrf_enforced_requires_token_then_succeeds`: CSRF 보호가 꺼지거나(토큰 없는 POST가 403이 아님) 토큰 포함 제출 경로가 깨지면.
- `test_browser_fills_and_submits_contact_form`: 실제 브라우저에서 폼을 채워 제출했을 때 감사 문구가 안 뜨거나 서버가 제출을 저장하지 않으면 (HTML 폼 제출 경로, 필드 name, 선택 상자 조작 포함).

## 5. 특이사항
- **오류 문구는 "제목" 칸만 보인다 (버그처럼 보임, 그대로 고정).** `templates/base/form_page.html` 이 `form.subject.errors` 만 출력한다. 이름·이메일·본문·purpose가 비었거나 이메일 형식이 틀려도 서버 응답에는 오류 문구가 없고 폼이 입력값만 유지한 채 다시 나온다(브라우저의 `required` 속성·type=email 검사에 의존). 제목 칸의 "This field is required." / "Ensure this value has at most 255 characters (it has 256)." 만 보인다.
- 유효 제출은 **리다이렉트 없이 POST 응답 그대로 200으로 감사 화면**을 그린다(Location 없음). 골든에 기록해 두었으나 단언은 "최종 화면이 같다"(follow=True)로만 걸었다. 승급 후 PRG(리다이렉트) 방식으로 바뀌어도 사용자가 보는 것은 같으므로 통과시키기 위함이다.
- 공백뿐인 본문("   ")은 거부된다(Django 필드가 strip). select에 없는 값("Nope")은 서버에서 거부되지만 화면에는 오류 문구가 없다.
- 감사 화면 보이는 글자(`<main>`): "Contact Us Thanks! We've received your message and will get back to you shortly."
- 메일: dev 설정은 콘솔 백엔드지만 pytest 가 locmem 으로 바꾸므로 `django.core.mail.outbox` 로 확인했다. 제목 "Contact message from Wagtail Demo site", 보내는이 you@example.com, 받는이 us@example.com, 본문은 `라벨: 값` 줄들(plain text). 브라우저 e2e 의 서버 프로세스는 콘솔 백엔드라 메일을 확인하지 않는다.
- **CSRF**: Django 테스트 클라이언트는 기본적으로 CSRF를 건너뛰므로 `Client(enforce_csrf_checks=True)` 경로를 따로 1개 검증했다(토큰 없음 403 / GET 응답의 hidden 토큰 사용 시 200+기록 1건). 브라우저 e2e 도 실제 토큰 경로를 지난다.
- 시드 DB에 이미 문의 제출 1건(Scot Hacker, 2019-02-15)이 있다. 제출 수는 항상 "증가분"으로 단언하고, 시드 기록은 data 영역 골든과 맞춘다.
- 브라우저 e2e 는 서버 프로세스의 DB에 제출 1건을 만든다. 끝에서(`finally`) `django_db_blocker.unblock()` 로 그 제출을 직접 지워 같은 세션의 다른 테스트(특히 test_data의 제출 목록)에 영향이 없다. 연달아 돌려 확인했다(test_contact → test_data 순서 통과).
- 폼 필드 추출은 클래스 이름이 아니라 `method=post` 이면서 `name=subject` 입력이 있는 `<form>`, `label[for]`, input/select/textarea, `<main>` 같은 의미 요소만 쓴다. 필수 표시는 라벨 옆 `*` 글자로 본다(`required` 속성은 select에 안 붙어 일관되지 않아 쓰지 않음). select의 "채워진 값"은 선택된 option, 없으면 첫 option(브라우저가 보여 주는 값)으로 정규화했다.

## 6. 못 한 것 · 사용자 결정
- 앱 코드를 망가뜨리는 변이 실험은 하지 않았다(메인이 수행). 변이 후보: 감사 화면 템플릿(`form_page_landing.html`) 변경/`thank_you_text` 숨김, FormField 하나 제거, 이메일 필드 required 해제, `to_address` 변경, 폼 템플릿에서 `{% csrf_token %}` 제거(→ 브라우저 e2e와 CSRF 테스트가 실패).
- 사용자 결정: 오류 문구가 제목 칸만 나오는 현재 동작을 승급 중에도 그대로 둘지(테스트는 그대로를 요구한다).
- 인프라 참고: `python -m tests.capture.<영역>` 로 만든 임시 DB 폴더(`%TEMP%/bakery_testdb_*`)가 종료 후 지워지지 않고 남는다(sqlite 연결이 열려 있어 `rmtree(ignore_errors=True)` 가 실패하는 것으로 보임). pytest 실행은 남기지 않았다. 고치지 않고 보고만 한다.
