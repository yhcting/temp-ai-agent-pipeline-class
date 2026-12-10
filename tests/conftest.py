import hashlib
import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from tests.helpers import ROOT

# Playwright(sync)와 Django ORM을 한 프로세스에서 쓰기 위한 표준 우회
os.environ.setdefault('DJANGO_ALLOW_ASYNC_UNSAFE', 'true')


@pytest.fixture(scope='session')
def django_db_setup(django_db_blocker):
    """테스트 DB를 새로 만들지 않는다. settings_test가 골든 복사본을 이미 가리킨다.

    복사본에 migrate를 돌린다. 현재 판(2.16)에서는 적용할 것이 없어 아무 일도 하지 않고,
    목표 판이 새 마이그레이션을 요구하면 복사본(골든 원본이 아님)에만 적용된다.
    """
    from django.core.management import call_command

    with django_db_blocker.unblock():
        call_command('migrate', interactive=False, verbosity=0)


@pytest.fixture(autouse=True)
def _db_access(request):
    """모든 테스트가 골든 복사본 DB를 읽을 수 있게 한다. 쓰기는 테스트가 끝나면 롤백된다.

    browser 마커 테스트는 별도 서버 프로세스(bakery_server)를 쓰므로 이 프로세스의 DB가 필요 없다.
    """
    if request.node.get_closest_marker('browser'):
        return
    request.getfixturevalue('db')


@pytest.fixture(scope='session', autouse=True)
def _golden_is_untouched():
    """세션 시작·끝에 골든 DB 원본이 그대로인지, 테스트가 복사본을 쓰는지 확인한다."""
    from django.conf import settings

    golden = ROOT / 'golden' / 'db.sqlite3'
    expected = (ROOT / 'golden' / 'db.sqlite3.sha256').read_text().split()[0]

    def digest():
        return hashlib.sha256(golden.read_bytes()).hexdigest()

    assert os.path.abspath(settings.DATABASES['default']['NAME']) != str(golden), '골든 원본을 직접 쓰고 있다'
    assert digest() == expected, '골든 DB가 이미 변했다'
    yield
    from django.db import connections

    connections.close_all()  # Windows에서 임시 복사본을 지우려면 연결을 닫아야 한다
    assert digest() == expected, '테스트가 골든 DB를 변경했다'


@pytest.fixture
def client():
    """Wagtail Site 레코드(127.0.0.1:8000)와 같은 호스트로 요청하는 클라이언트.

    기본 호스트 'testserver'로는 Wagtail이 사이트를 못 찾아 홈이 404가 된다.
    """
    from django.test import Client

    return Client(HTTP_HOST='127.0.0.1:8000')


@pytest.fixture(scope='session')
def bakery_server(django_db_setup):
    """브라우저 테스트용 서버. 별도 프로세스로 runserver를 띄우고 끝나면 이 프로세스만 종료한다.

    pytest-django의 live_server는 테스트가 끝날 때 DB를 비워서 쓰지 않는다.
    서버 프로세스는 이 세션의 골든 복사본 DB를 같이 쓴다(BAKERY_TEST_DB). 브라우저 테스트는 읽기만 한다.
    django_db_setup을 요구해 서버를 띄우기 전에 복사본에 migrate가 끝나 있게 한다(브라우저 테스트만 따로 돌릴 때를 위해).
    """
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    from django.conf import settings

    env = dict(
        os.environ, DJANGO_SETTINGS_MODULE='tests.settings_test', PYTHONIOENCODING='utf-8',
        BAKERY_TEST_DB=settings.DATABASES['default']['NAME'],
    )
    proc = subprocess.Popen(
        [sys.executable, 'manage.py', 'runserver', '--noreload', '--settings=tests.settings_test', f'127.0.0.1:{port}'],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + '/', timeout=2).read()
                break
            except Exception:
                if proc.poll() is not None:
                    raise RuntimeError('테스트 서버가 시작되지 못했다')
                time.sleep(0.3)
        else:
            raise RuntimeError('테스트 서버가 응답하지 않는다')
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
