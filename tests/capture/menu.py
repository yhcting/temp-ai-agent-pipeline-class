"""menu 골든 캡처. 실행: python -m tests.capture.menu (저장소 루트, legacy 환경, 1단계에서 1회)

저장: tests/golden/menu_links.json    - 홈의 로고·상단 메뉴, 메뉴 목적지 응답, 모든 화면의 메뉴 일치 여부
      tests/golden/menu_browser.json  - Chromium에서 폭별 메뉴/☰ 단추 상태와 ☰ 열고 닫기 관찰 결과
"""
from tests.capture._env import client, env_info, settings  # noqa: F401  (django.setup() 포함)
from tests.helpers import save_golden, soup, text

import os
import socket
import subprocess
import sys
import time
import urllib.request

from tests.helpers import ROOT

NAV_LABEL = 'Primary site navigation'
LOGO_TEXT = 'The Wagtail Bakery'


def menu_links(s):
    """상단 메뉴(aria-label='Primary site navigation')의 링크를 (글자, href) 순서대로."""
    nav = s.find('nav', attrs={'aria-label': NAV_LABEL})
    return [[text(a), a['href']] for a in nav.find_all('a', href=True)]


def logo_link(s):
    links = [a for a in s.find_all('a', href=True) if text(a) == LOGO_TEXT]
    return [[text(a), a['href']] for a in links]


def page_facts(response):
    s = soup(response)
    h1 = s.find('h1')
    return {'status': response.status_code, 'title': text(s.find('title')), 'h1': text(h1) if h1 else None}


CRAWL_RULE = ('홈에서 시작해 같은 사이트 안의 a[href] 중 "/"로 시작하는 경로를 따라간다(쿼리·#는 뗀다). '
              '/media/ /static/ /admin/ /django-admin/ /documents/ /api/ /__debug__/ /favicon.ico 는 따라가지 않는다. '
              '리다이렉트는 따라가며, 값은 경로별 {최종 응답 코드, 최종 경로}.')
SKIP_PREFIXES = ('/media/', '/static/', '/admin/', '/django-admin/', '/documents/', '/api/', '/__debug__/', '/favicon.ico')


def crawl(c, live_urls):
    from urllib.parse import urldefrag, urlsplit
    seen, queue = {}, ['/']
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        r = c.get(path, follow=True)
        final = urlsplit(r.redirect_chain[-1][0]).path if r.redirect_chain else path
        seen[path] = {'status': r.status_code, 'final': final}
        if r.status_code != 200 or 'text/html' not in r.get('Content-Type', ''):
            continue
        for a in soup(r).find_all('a', href=True):
            href = urldefrag(a['href'])[0]
            if not href.startswith('/') or href.startswith('//'):
                continue
            target = urlsplit(href).path
            if target and not target.startswith(SKIP_PREFIXES) and target not in seen:
                queue.append(target)
    reached = {v['final'] for v in seen.values()}
    return dict(sorted(seen.items())), sorted(u for u in live_urls if u not in reached)


def capture_links():
    try:
        from wagtail.models import Page  # Wagtail 3+
    except ImportError:
        from wagtail.core.models import Page  # Wagtail 2.x

    c = client()
    home = c.get('/')
    assert home.status_code == 200
    hs = soup(home)
    menu = menu_links(hs)
    destinations = {}
    for _label, href in menu:
        destinations[href] = page_facts(c.get(href))
    logo = logo_link(hs)
    home_facts = page_facts(home)
    # 모든 라이브 페이지(루트 제외)와 404 화면에서 메뉴·로고가 홈과 같은지
    urls = sorted(p.url for p in Page.objects.live().filter(depth__gt=1).specific() if p.url)
    other = {}
    for url in urls:
        r = c.get(url)
        assert r.status_code == 200, (url, r.status_code)
        rs = soup(r)
        other[url] = {'menu': menu_links(rs), 'logo': logo_link(rs)}
    # DEBUG=True에서는 Django 기술 404 화면이 뜨므로, 사이트의 404.html은 DEBUG=False로 낸다
    settings.DEBUG = False
    try:
        r404 = c.get('/this-page-does-not-exist/')
    finally:
        settings.DEBUG = True
    s404 = soup(r404)
    other['/this-page-does-not-exist/'] = {'menu': menu_links(s404), 'logo': logo_link(s404), 'status': r404.status_code,
                                           'debug': False}
    # dev 서버의 /test404/ (404.html을 그대로 보여 주는 개발용 경로)
    rt = c.get('/test404/')
    other['/test404/'] = {'menu': menu_links(soup(rt)), 'logo': logo_link(soup(rt)), 'status': rt.status_code}
    reachable, unreachable = crawl(c, urls)
    # 시드 데이터에서 메뉴에 하위 메뉴(드롭다운)가 있는지 관찰
    submenu = hs.find_all('ul', class_='dropdown-menu')
    save_golden('menu_links.json', {
        'env': env_info(),
        'note': '메뉴는 홈 렌더링에서 캡처. pages_menu는 라이브 페이지 전체와 404 화면의 메뉴·로고(홈과 같아야 함).',
        'home': home_facts,
        'logo': logo,
        'menu': menu,
        'submenu_count_in_seed': len(submenu),
        'destinations': destinations,
        'pages_menu': other,
        'crawl_rule': CRAWL_RULE,
        'reachable_from_home': reachable,
        'live_pages_not_reachable': unreachable,
    })
    return menu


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


def capture_browser(menu):
    import re

    from playwright.sync_api import expect, sync_playwright

    labels = [m[0] for m in menu]
    proc, url = start_server()
    result = {'env': env_info(), 'selectors': {
        'toggle': "role=button name=/Mobile menu|Toggle navigation/",
        'menu_links': f"role=navigation name='{NAV_LABEL}' (include_hidden) > text=<menu label> (exact)",
    }}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            result['chromium'] = browser.version
            widths = {}
            for width in (375, 767, 768, 1280):
                ctx = browser.new_context(viewport={'width': width, 'height': 700})
                page = ctx.new_page()
                page.goto(url + '/')
                page.wait_for_load_state('load')
                nav = page.get_by_role('navigation', name=NAV_LABEL, include_hidden=True)
                toggle = page.get_by_role('button', name=re.compile('Mobile menu|Toggle navigation'))
                def item(label, nav=nav):
                    loc = nav.get_by_text(label, exact=True)
                    assert loc.count() == 1, label
                    return loc.first
                visible_links = [l for l in labels if item(l).is_visible()]
                widths[str(width)] = {'toggle_visible': toggle.count() > 0 and toggle.first.is_visible(),
                                      'menu_links_visible': visible_links}
                ctx.close()
            result['widths'] = widths

            # 좁은 화면에서 ☰ 열고 닫기
            ctx = browser.new_context(viewport={'width': 375, 'height': 700})
            page = ctx.new_page()
            page.goto(url + '/')
            nav = page.get_by_role('navigation', name=NAV_LABEL, include_hidden=True)
            toggle = page.get_by_role('button', name=re.compile('Mobile menu|Toggle navigation'))

            def item(label):
                loc = nav.get_by_text(label, exact=True)
                assert loc.count() == 1, label
                return loc.first

            def state():
                return {'visible_links': [l for l in labels if item(l).is_visible()],
                        'aria_expanded': toggle.first.get_attribute('aria-expanded')}
            seq = {'initial': state()}
            toggle.first.click()
            expect(item(labels[0])).to_be_visible()
            page.wait_for_timeout(1000)
            seq['opened'] = state()
            toggle.first.click()
            expect(item(labels[0])).to_be_hidden()
            page.wait_for_timeout(1000)
            seq['closed_again'] = state()
            # 열린 메뉴의 링크를 눌러 이동
            toggle.first.click()
            expect(item(labels[0])).to_be_visible()
            page.wait_for_timeout(1000)
            item(labels[0]).click()
            page.wait_for_load_state('load')
            seq['after_click_first_link'] = {'url_path': page.url.replace(url, ''), 'clicked': labels[0]}
            result['narrow_sequence'] = seq
            ctx.close()
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    save_golden('menu_browser.json', result)
    return result


if __name__ == '__main__':
    m = capture_links()
    r = capture_browser(m)
    print(r)
