"""캡처 스크립트 공통 시작 코드. 실행: python -m tests.capture.<이름>  (저장소 루트에서, legacy 환경)

캡처는 1단계에서 현재 판(Wagtail 2.16)으로 한 번만 한다. 결과는 커밋되고 이후 다시 만들지 않는다.
"""
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tests.settings_test')
os.environ.setdefault('PYTHONIOENCODING', 'utf-8')

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.test import Client  # noqa: E402

settings.DEBUG = True  # pytest의 django_debug_mode = true 와 같은 조건

import atexit  # noqa: E402

from django.db import connections  # noqa: E402

atexit.register(connections.close_all)  # Windows에서 임시 DB 복사본을 지우려면 연결을 닫아야 한다


def env_info():
    import wagtail
    return {'django': django.get_version(), 'wagtail': wagtail.__version__, 'python': sys.version.split()[0]}


def client():
    return Client(HTTP_HOST='127.0.0.1:8000')  # conftest의 client 픽스처와 같은 호스트
