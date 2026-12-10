"""메뉴(request.md "유지할 기능": 홈과 위 메뉴로 모든 화면에 간다. 좁은 화면에서는 ☰ 단추로 메뉴가 열린다).

기대값은 모두 tests/golden/menu_links.json · menu_browser.json (python -m tests.capture.menu 로 1단계에서 캡처).
단언은 보이는 글자·href·응답 코드·보이는 상태에만 건다. 마크업·클래스·템플릿에는 걸지 않는다.
브라우저 셀렉터: 메뉴는 role=navigation + 이름 "Primary site navigation", 항목은 보이는 글자(exact),
☰ 단추는 role=button + 이름 "Mobile menu"/"Toggle navigation". 클래스·id·data-* 에는 의존하지 않는다.
"""
import re
from urllib.parse import urldefrag, urlsplit

import pytest

from tests.helpers import load_golden, soup, text

LINKS = load_golden('menu_links.json')
BROWSER = load_golden('menu_browser.json')

NAV_LABEL = 'Primary site navigation'
TOGGLE_NAME = re.compile('Mobile menu|Toggle navigation')


def nav_links(s):
    nav = s.find('nav', attrs={'aria-label': NAV_LABEL})
    assert nav is not None, '상단 메뉴(nav)가 없다'
    return [[text(a), a['href']] for a in nav.find_all('a', href=True)]


def logo_links(s):
    return [[text(a), a['href']] for a in s.find_all('a', href=True) if text(a) == LINKS['logo'][0][0]]


def facts(response):
    s = soup(response)
    h1 = s.find('h1')
    return {'status': response.status_code, 'title': text(s.find('title')), 'h1': text(h1) if h1 else None}


# ---------------------------------------------------------------- HTTP: 홈과 상단 메뉴

def test_home_top_menu_links_match_golden(client):
    """홈의 상단 메뉴 항목(글자와 href, 순서)이 캡처와 같다. [메뉴]"""
    r = client.get('/')
    assert r.status_code == LINKS['home']['status']
    assert nav_links(soup(r)) == LINKS['menu']


def test_home_has_no_submenus_as_in_seed(client):
    """시드 데이터에서 상단 메뉴에 하위 메뉴(드롭다운)가 없다는 현재 상태를 지킨다(링크 수가 늘면 실패). [메뉴]"""
    s = soup(client.get('/'))
    nav = s.find('nav', attrs={'aria-label': NAV_LABEL})
    assert len(nav.find_all('a', href=True)) == len(LINKS['menu']) + LINKS['submenu_count_in_seed']


def test_home_logo_links_to_home(client):
    """로고(The Wagtail Bakery)가 홈("/")으로 가고, 홈이 캡처한 제목으로 열린다. [메뉴: 홈]"""
    r = client.get('/')
    assert logo_links(soup(r)) == LINKS['logo']
    target = LINKS['logo'][0][1]
    assert facts(client.get(target)) == LINKS['home']


@pytest.mark.parametrize('href', [h for _, h in LINKS['menu']])
def test_menu_destination_reachable_with_golden_title(client, href):
    """각 메뉴 링크가 200으로 열리고 탭 제목과 화면 제목(h1)이 캡처와 같다. [메뉴: 모든 화면에 간다]"""
    assert facts(client.get(href)) == LINKS['destinations'][href]


@pytest.mark.parametrize('url', [u for u in LINKS['pages_menu'] if not u.startswith('/this-page') and u != '/test404/'])
def test_every_live_page_shows_same_menu_and_logo(client, url):
    """홈 말고도 모든 공개 페이지에서 같은 상단 메뉴·로고가 보인다(어느 화면에서나 다른 화면으로 간다). [메뉴]"""
    r = client.get(url)
    assert r.status_code == 200
    s = soup(r)
    assert nav_links(s) == LINKS['menu']
    assert logo_links(s) == LINKS['logo']


def test_not_found_page_still_shows_menu(client, settings):
    """없는 주소의 404 화면(DEBUG=False일 때의 사이트 404.html)에서도 상단 메뉴·로고가 보인다. [메뉴]"""
    settings.DEBUG = False  # DEBUG=True에서는 Django 기술 404 화면이 대신 뜬다
    key = '/this-page-does-not-exist/'
    r = client.get(key)
    assert r.status_code == LINKS['pages_menu'][key]['status'] == 404
    s = soup(r)
    assert nav_links(s) == LINKS['pages_menu'][key]['menu']
    assert logo_links(s) == LINKS['pages_menu'][key]['logo']


def test_dev_404_template_route_shows_menu(client):
    """개발용 /test404/ (404 화면 템플릿)에도 상단 메뉴가 보인다. [메뉴]"""
    r = client.get('/test404/')
    assert r.status_code == LINKS['pages_menu']['/test404/']['status']
    assert nav_links(soup(r)) == LINKS['menu']


def test_all_screens_reachable_from_home_by_links(client):
    """홈에서 링크만 따라가 닿는 화면(경로와 최종 응답)이 캡처와 같고, 라이브 페이지 중 못 닿는 것도 캡처와 같다. [메뉴: 모든 화면에 간다]"""
    skip = ('/media/', '/static/', '/admin/', '/django-admin/', '/documents/', '/api/', '/__debug__/', '/favicon.ico')  # = crawl_rule
    seen, queue = {}, ['/']
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        r = client.get(path, follow=True)
        final = urlsplit(r.redirect_chain[-1][0]).path if r.redirect_chain else path
        seen[path] = {'status': r.status_code, 'final': final}
        if r.status_code != 200 or 'text/html' not in r.get('Content-Type', ''):
            continue
        for a in soup(r).find_all('a', href=True):
            href = urldefrag(a['href'])[0]
            if not href.startswith('/') or href.startswith('//'):
                continue
            target = urlsplit(href).path
            if target and not target.startswith(skip) and target not in seen:
                queue.append(target)
    assert seen == LINKS['reachable_from_home']
    try:
        from wagtail.models import Page  # Wagtail 3+
    except ImportError:
        from wagtail.core.models import Page  # Wagtail 2.x
    live = sorted(p.url for p in Page.objects.live().filter(depth__gt=1).specific() if p.url)
    reached = {v['final'] for v in seen.values()}
    assert sorted(u for u in live if u not in reached) == LINKS['live_pages_not_reachable']


# ---------------------------------------------------------------- 브라우저: 넓은 화면 / 좁은 화면 ☰ 단추

def _menu_item(page, label):
    nav = page.get_by_role('navigation', name=NAV_LABEL, include_hidden=True)
    loc = nav.get_by_text(label, exact=True)
    assert loc.count() == 1, f'메뉴 항목 {label!r}가 {loc.count()}개'
    return loc.first


def _toggle(page):
    return page.get_by_role('button', name=TOGGLE_NAME)


def _visible_items(page):
    return [label for label, _ in LINKS['menu'] if _menu_item(page, label).is_visible()]


def _open_home(page, url, width):
    page.set_viewport_size({'width': width, 'height': 700})
    assert page.goto(url + '/').status == 200
    page.wait_for_load_state('load')


@pytest.mark.browser
def test_wide_screen_shows_menu_without_toggle_button(bakery_server, page):
    """넓은 화면(1280)에서는 ☰ 단추 없이 모든 메뉴 항목이 바로 보인다. [메뉴]"""
    _open_home(page, bakery_server, 1280)
    assert _toggle(page).count() == 0 or not _toggle(page).first.is_visible()
    assert _visible_items(page) == [label for label, _ in LINKS['menu']]
    assert BROWSER['widths']['1280'] == {'toggle_visible': False, 'menu_links_visible': _visible_items(page)}


@pytest.mark.browser
@pytest.mark.parametrize('width', sorted(BROWSER['widths'], key=int))
def test_menu_and_toggle_visibility_by_width_matches_golden(bakery_server, page, width):
    """폭(375·767·768·1280)별로 ☰ 단추와 메뉴 항목이 보이는 상태가 캡처와 같다(접힘 기준폭 포함). [메뉴: 좁은 화면]"""
    _open_home(page, bakery_server, int(width))
    toggle_visible = _toggle(page).count() > 0 and _toggle(page).first.is_visible()
    assert {'toggle_visible': toggle_visible, 'menu_links_visible': _visible_items(page)} == BROWSER['widths'][width]


@pytest.mark.browser
def test_narrow_screen_menu_collapsed_then_toggle_opens_and_closes(bakery_server, page):
    """좁은 화면(375)에서 메뉴는 처음엔 접혀 있고, ☰ 단추를 누르면 모든 항목이 보이며 다시 누르면 접힌다. [메뉴: ☰]"""
    from playwright.sync_api import expect

    seq = BROWSER['narrow_sequence']
    _open_home(page, bakery_server, 375)
    first = _menu_item(page, LINKS['menu'][0][0])
    assert _toggle(page).first.is_visible()
    assert _visible_items(page) == seq['initial']['visible_links'] == []

    _toggle(page).first.click()
    expect(first).to_be_visible()
    page.wait_for_timeout(1000)  # 펼침 애니메이션이 끝난 뒤의 모습을 본다
    assert _visible_items(page) == seq['opened']['visible_links']

    _toggle(page).first.click()
    expect(first).to_be_hidden()
    page.wait_for_timeout(1000)
    assert _visible_items(page) == seq['closed_again']['visible_links'] == []


@pytest.mark.browser
def test_toggle_button_reports_expanded_state(bakery_server, page):
    """☰ 단추의 열림 상태(aria-expanded)가 접힘 false → 열림 true → 접힘 false 로 바뀐다(보조기기용). [메뉴: ☰]"""
    from playwright.sync_api import expect

    seq = BROWSER['narrow_sequence']
    _open_home(page, bakery_server, 375)
    btn = _toggle(page).first
    first = _menu_item(page, LINKS['menu'][0][0])
    assert btn.get_attribute('aria-expanded') == seq['initial']['aria_expanded']
    btn.click()
    expect(first).to_be_visible()
    assert btn.get_attribute('aria-expanded') == seq['opened']['aria_expanded']
    btn.click()
    expect(first).to_be_hidden()
    assert btn.get_attribute('aria-expanded') == seq['closed_again']['aria_expanded']


@pytest.mark.browser
@pytest.mark.parametrize('index', range(len(LINKS['menu'])))
def test_narrow_screen_opened_menu_item_navigates(bakery_server, page, index):
    """좁은 화면에서 ☰를 연 뒤 각 메뉴 항목을 누르면 그 목적지로 이동하고 제목이 캡처와 같다. [메뉴: 좁은 화면에서 모든 화면에 간다]"""
    from playwright.sync_api import expect

    label, href = LINKS['menu'][index]
    _open_home(page, bakery_server, 375)
    _toggle(page).first.click()
    item = _menu_item(page, label)
    expect(item).to_be_visible()
    page.wait_for_timeout(1000)
    item.click()
    page.wait_for_load_state('load')
    assert urlsplit(page.url).path == href
    assert re.sub(r'\s+', ' ', page.title()).strip() == LINKS['destinations'][href]['title']


@pytest.mark.browser
def test_wide_screen_menu_item_navigates(bakery_server, page):
    """넓은 화면에서 메뉴 항목(첫 항목)을 누르면 목적지로 이동한다. [메뉴]"""
    label, href = LINKS['menu'][0]
    _open_home(page, bakery_server, 1280)
    _menu_item(page, label).click()
    page.wait_for_load_state('load')
    assert urlsplit(page.url).path == href


@pytest.mark.browser
def test_logo_navigates_home_from_inner_page(bakery_server, page):
    """안쪽 화면(/about/)에서 로고를 누르면 홈으로 돌아온다. [메뉴: 홈]"""
    _open_home(page, bakery_server, 1280)
    page.goto(bakery_server + '/about/')
    page.get_by_role('link', name=LINKS['logo'][0][0], exact=True).first.click()
    page.wait_for_load_state('load')
    assert urlsplit(page.url).path == LINKS['logo'][0][1]
    assert re.sub(r'\s+', ' ', page.title()).strip() == LINKS['home']['title']
