# CLAUDE.md — bakerydemo 현대화

일반 작업 원칙은 `AGENTS.md`를 따른다. 무엇을 왜는 `notes/request.md`, 어떻게는 `notes/plan.md`, 단계별 진행 기록은 `notes/step-N-<title>.md`.
작업을 시작하기 전에 가장 최근 `notes/step-*.md`를 읽어 현재 상태를 파악한다.

## 기록 규칙
단계 문서(`notes/step-N-<title>.md`)에는 수행 내용·테스트 종류와 결과와 함께 **결정 기록**(날짜·결정자·내용·이유)과 미결 항목을 반드시 남긴다. 사용자가 내린 결정은 "사용자"로 구분해 적는다.

## 불변 규칙
1. 2·3단계에서 `tests/`와 `tests/golden/`은 수정하지 않는다. 실패하면 앱 코드를 고친다. 테스트가 틀렸다고 보이면 고치지 말고 보고한다.
2. 기대값은 "지금(Wagtail 2.16) 사이트가 실제로 낸 결과"를 캡처한 것이다. 코드를 읽고 추측한 값을 쓰지 않는다.
3. `golden/db.sqlite3`는 읽기 전용 원본이다. 실행·마이그레이션은 복사본에서 한다. (`golden/db.sqlite3.sha256`로 무결성 확인)
4. 푸시·PR·태그 삭제처럼 외부에 영향을 주는 일은 사용자 확인 후에만 한다.
5. 비밀값을 새로 만들거나 커밋하지 않는다.

## 환경
- 현재 판(legacy): `.venv` — Python 3.10.22, Django 4.0.10, Wagtail 2.16.3. 1단계 테스트 작성·캡처는 여기서 한다.
- 목표 판: `.venv312`(2단계에서 만든다) — Python 3.12.
- 활성화 없이 실행: `.venv/Scripts/python.exe <명령>` (Git Bash) 또는 `.\.venv\Scripts\python.exe` (PowerShell).
- Windows 콘솔이 cp949라서 출력에 비ASCII가 있으면 `PYTHONIOENCODING=utf-8`을 붙인다.

## 자주 쓰는 명령 (legacy 환경)
```
.venv/Scripts/python.exe manage.py check
.venv/Scripts/python.exe manage.py runserver 8011 --noreload     # 쓴 뒤에는 직접 띄운 프로세스만 종료
.venv/Scripts/python.exe -m pytest -q                            # 1단계 이후
.venv/Scripts/python.exe -m pip_audit -l                         # 취약점
.venv/Scripts/python.exe -m playwright install chromium          # 브라우저(이미 설치됨)
```

## 완료 조건
1. Wagtail 8.1 · Django 6 · Python 3.12로 돈다 (목표 판은 2단계 시작 때 PyPI와 대조해 확정)
2. 유저 기능이 그대로다: 기능 테스트 전부 통과 + 화면이 원본과 같다
3. 외부 연동 API 응답과 DB 데이터가 그대로다: 같은 테스트 + 페이지 31·이미지 37 (`golden/counts.json`)
4. 기준점과 결과가 커밋되어 있다
