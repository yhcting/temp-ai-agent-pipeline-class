"""visual 골든 캡처. 실행: python -m tests.capture.visual (저장소 루트, legacy 환경, 1단계에서 1회)

저장: tests/golden/visual_screens/<화면>-<desktop|mobile>.png   (Chromium 전체 페이지 스크린샷)
      tests/golden/visual_screens.json                          (화면 목록·뷰포트·촬영 조건·환경·PNG 크기)
환경변수 VISUAL_OUT=<폴더> 를 주면 PNG를 거기에 저장한다(안정성 실험용. JSON은 쓰지 않는다).

촬영 조건(테스트 tests/test_visual.py 의 shoot()와 같아야 한다):
- 뷰포트: desktop 1280x800, mobile 375x800, deviceScaleFactor 1, locale en-US, 모션 줄임, 전체 페이지
- 외부 사이트(127.0.0.1 이 아닌 주소) 요청은 막는다: 매장 화면의 Google Maps 스크립트가 오프라인/네트워크에 따라 달라지므로
- 매장 화면의 "영업 중/영업 종료" 문구는 서버 시각에 따라 바뀌므로 응답 HTML에서 고정 문구로 바꾼다
  (문구 자체는 test_locations 영역이 지킨다)
"""
from tests.capture._env import env_info, settings  # noqa: F401  (django.setup() 포함)
from tests.helpers import GOLDEN_DIR, ROOT, save_golden

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SCREENS = [
    ('home', '/'),
    ('blog_index', '/blog/'),
    ('blog_post', '/blog/wild-yeast/'),
    ('breads_index', '/breads/'),
    ('bread', '/breads/anadama-bread/'),
    ('locations_index', '/locations/'),
    ('location', '/locations/reykjavik/'),
    ('gallery', '/gallery/'),
    ('about', '/about/'),
    ('contact', '/contact-us/'),
    ('search', '/search/?q=bread'),
    ('not_found', '/test404/'),
]
VIEWPORTS = {'desktop': {'width': 1280, 'height': 800}, 'mobile': {'width': 375, 'height': 800}}

OPEN_TEXT = 'This location is currently open'
CLOSED_TEXT = 'Sorry, this location is currently closed'


def start_server():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    env = dict(os.environ, DJANGO_SETTINGS_MODULE='tests.settings_test', PYTHONIOENCODING='utf-8',
               BAKERY_TEST_DB=settings.DATABASES['default']['NAME'])
    proc = subprocess.Popen(
        [sys.executable, 'manage.py', 'runserver', '--noreload', '--settings=tests.settings_test', f'127.0.0.1:{port}'],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f'http://127.0.0.1:{port}'
    for _ in range(100):
        try:
            urllib.request.urlopen(url + '/', timeout=2).read()
            return proc, url
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError('서버 시작 실패')
            time.sleep(0.3)
    proc.kill()
    raise RuntimeError('서버 무응답')


def shoot(browser, base_url, path, viewport):
    """한 화면을 전체 페이지 PNG(bytes)로 찍는다."""
    ctx = browser.new_context(viewport=viewport, device_scale_factor=1, locale='en-US', reduced_motion='reduce')
    page = ctx.new_page()

    def route(r):
        req = r.request
        if not req.url.startswith(base_url):
            return r.abort()
        if req.resource_type == 'document':
            resp = r.fetch()
            body = resp.text().replace(CLOSED_TEXT, OPEN_TEXT)
            return r.fulfill(response=resp, body=body)
        return r.continue_()

    page.route('**/*', route)
    page.goto(base_url + path, wait_until='load')
    page.wait_for_load_state('networkidle')
    page.evaluate('document.fonts.ready')
    png = page.screenshot(full_page=True, animations='disabled')
    ctx.close()
    return png


def main():
    from PIL import Image
    import io
    from playwright.sync_api import sync_playwright

    out_override = os.environ.get('VISUAL_OUT')
    out_dir = Path(out_override) if out_override else GOLDEN_DIR / 'visual_screens'
    out_dir.mkdir(parents=True, exist_ok=True)
    proc, url = start_server()
    sizes = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            chromium = browser.version
            for name, path in SCREENS:
                for vp_name, vp in VIEWPORTS.items():
                    png = shoot(browser, url, path, vp)
                    im = Image.open(io.BytesIO(png)).convert('RGB')
                    im.save(out_dir / f'{name}-{vp_name}.png', optimize=True)  # 화소는 그대로, 파일만 더 작게
                    sizes[f'{name}-{vp_name}'] = list(im.size)
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    if not out_override:
        save_golden('visual_screens.json', {
            'env': env_info(), 'chromium': chromium,
            'viewports': VIEWPORTS,
            'screens': [{'name': n, 'path': p} for n, p in SCREENS],
            'png_size': sizes,
            'shooting': '전체 페이지, deviceScaleFactor 1, locale en-US, reduced_motion, 외부 요청 차단, 매장 영업 문구 고정(open)',
        })
    print(sizes)


if __name__ == '__main__':
    main()
