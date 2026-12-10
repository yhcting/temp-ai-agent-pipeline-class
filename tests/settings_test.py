"""테스트·캡처용 설정.

골든 DB(golden/db.sqlite3)를 임시 폴더에 복사해 그 복사본을 쓴다. 골든 원본은 절대 열지 않는다.
dev 설정을 그대로 쓰되, 응답 HTML에 끼어드는 debug toolbar만 뺀다.
"""
import atexit
import os
import shutil
import tempfile

from bakerydemo.settings.dev import *  # noqa: F401,F403

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.environ.get('BAKERY_TEST_DB'):  # 브라우저 테스트의 서버 프로세스: 부모가 만든 복사본을 같이 쓴다
    _db = os.environ['BAKERY_TEST_DB']
else:
    _tmp = tempfile.mkdtemp(prefix='bakery_testdb_')
    atexit.register(shutil.rmtree, _tmp, ignore_errors=True)
    _db = os.path.join(_tmp, 'db.sqlite3')
    shutil.copyfile(os.path.join(ROOT, 'golden', 'db.sqlite3'), _db)

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': _db}}
MIDDLEWARE = [m for m in MIDDLEWARE if 'debug_toolbar' not in m]  # noqa: F405
