"""매장(locations) 영역: 영업시간과 영업 상태 문구가 보인다 — request.md "유지할 기능"의 '매장' 항목.

기대값은 tests/golden/locations_pages.json (시각과 무관한 것)과 locations_status.json (시각별 영업 상태).
캡처는 python -m tests.capture.locations 가 Wagtail 2.16 사이트에서 했다.

영업 상태는 LocationPage.is_open 이 '지금 시각'으로 계산하므로 freezegun 으로 시각을 고정한다.
(현재 사이트의 사실: 화요일·목요일은 항상 '닫힘'이다 — 아래 test_status 의 골든이 그대로 고정한다.)
"""
import pytest
from django.conf import settings
from freezegun import freeze_time

from tests._breads_extract import check_image_served
from tests._locations_extract import (
    KEY_PLACEHOLDER, extract_breadcrumb, extract_detail, extract_index, main_text, status_of,
)
from tests.helpers import load_golden, soup, text

PAGES = load_golden('locations_pages.json')
STATUS = load_golden('locations_status.json')
LOCATIONS = PAGES['locations']
SLUGS = [loc['slug'] for loc in LOCATIONS]
DETAIL_INSTANT = '2024-01-01T12:00:00'  # 골든의 상세 정보를 캡처한 시각(월요일 정오)


def _get_detail(client, loc, instant=DETAIL_INSTANT):
    with freeze_time(instant):
        response = client.get(loc['href'])
    assert response.status_code == 200
    return soup(response)


def test_db_operating_hours_match_golden():
    """DB의 매장 6곳 영업시간(요일·열고 닫는 시각·휴무)과 좌표가 골든과 같다 — '매장: 영업시간'."""
    from bakerydemo.locations.models import LocationPage, LocationsIndexPage

    pages = {p.title: p for p in LocationPage.objects.live().descendant_of(LocationsIndexPage.objects.get())}
    assert sorted(pages) == sorted(loc['title'] for loc in LOCATIONS)
    for loc in LOCATIONS:
        page = pages[loc['title']]
        actual = [
            [h.day, h.opening_time.isoformat() if h.opening_time else None,
             h.closing_time.isoformat() if h.closing_time else None, bool(h.closed)]
            for h in page.hours_of_operation.all().order_by('sort_order', 'id')
        ]
        assert actual == loc['db_hours'], loc['title']
        assert page.lat_long == loc['db_lat_long'], loc['title']


def test_time_zone_settings_are_the_captured_ones():
    """영업 상태 골든의 전제인 시간대 설정(TIME_ZONE=UTC, USE_TZ=True)이 그대로다 — '매장: 영업 상태'."""
    assert {'TIME_ZONE': settings.TIME_ZONE, 'USE_TZ': settings.USE_TZ} == STATUS['timezone_settings']


def test_index_lists_locations_by_title_with_address_and_map_link(client):
    """/locations/ 가 매장 6곳을 제목순으로, 주소·지도 링크·그림 alt/크기와 함께 보여 준다 — '매장'."""
    response = client.get('/locations/')
    assert response.status_code == 200
    s = soup(response)
    expected = PAGES['index']
    assert text(s.find('title')) == expected['document_title']
    assert text(s.find('main').find('h1')) == expected['h1']
    assert text(s.find('main').find('p')) == expected['introduction']
    assert extract_breadcrumb(s) == expected['breadcrumb']
    items = extract_index(s)
    sources = [it['img'].pop('src') for it in items]
    assert [{**it, 'img': {**it['img'], 'fetched_size': it['img']['size']}} for it in items] == expected['items']
    assert [i['title'] for i in items] == sorted(i['title'] for i in items)
    for src, it in zip(sources, items):  # 목록의 그림이 실제로 열린다(렌디션 생성 실패 감지)
        check_image_served(client, {'src': src, 'width': it['img']['size'][0], 'height': it['img']['size'][1]})


@pytest.mark.parametrize('loc', LOCATIONS, ids=SLUGS)
def test_detail_shows_hours_address_body_and_map(client, loc):
    """매장 상세가 영업시간·주소·소개·본문·지도 좌표를 골든대로 보여 준다(외부 호출 없이 HTML만) — '매장: 영업시간'."""
    s = _get_detail(client, loc)
    detail = extract_detail(s, settings.GOOGLE_MAP_API_KEY)
    expected = dict(loc['detail'])
    hero_url = detail.pop('hero_url')
    expected.pop('hero_fetched_size')
    body_fragments = detail.pop('body_fragments')
    expected_fragments = expected.pop('body_fragments')
    assert detail == expected
    # 본문 조각이 화면에 같은 순서로 모두 있다
    pos, body = 0, main_text(s)
    for fragment in expected_fragments:
        pos = body.index(fragment, pos) + len(fragment)
    assert body_fragments == expected_fragments
    assert KEY_PLACEHOLDER in expected['map_script_src']  # 키는 골든에 적지 않고 설정에서 읽는다


@pytest.mark.parametrize('loc', LOCATIONS, ids=SLUGS)
def test_detail_hero_image_is_generated_and_served(client, loc):
    """매장 상세의 큰 그림(히어로) URL이 200이고 골든과 같은 크기다(렌디션 생성 실패 감지) — '매장'."""
    detail = extract_detail(_get_detail(client, loc), settings.GOOGLE_MAP_API_KEY)
    width, height = loc['detail']['hero_fetched_size']
    check_image_served(client, {'src': detail['hero_url'], 'width': width, 'height': height})


@pytest.mark.parametrize('slug', SLUGS)
def test_status_phrase_matches_golden_at_every_captured_instant(client, slug):
    """고정한 시각마다(요일별 자정·정오·하루 끝, 여는/닫는 시각 앞뒤 1초, 날짜·해 경계) 영업 상태 문구가 골든과 같다 — '매장: 영업 상태 문구'."""
    mismatches = []
    href = next(loc['href'] for loc in LOCATIONS if loc['slug'] == slug)
    with freeze_time(DETAIL_INSTANT) as frozen:  # 시각마다 freeze_time 을 새로 열면 느리므로 한 번 열고 시각만 옮긴다
        for entry in STATUS['grid'][slug]:
            frozen.move_to(entry['instant'])
            response = client.get(href)
            assert response.status_code == 200, entry['instant']
            actual = status_of(soup(response))
            if actual != entry['status']:
                mismatches.append(f"{entry['instant']} ({entry['weekday']}, {entry['label']}): 골든 {entry['status']}, 지금 {actual}")
    assert len(STATUS['grid'][slug]) > 40
    assert not mismatches, '\n'.join(mismatches)


def test_status_phrases_are_the_golden_wording(client):
    """영업 상태 문구의 글자가 골든과 같고, 시각을 고정하지 않은 실제 시각에도 정확히 하나만 보인다 — '매장: 영업 상태 문구'."""
    for loc in LOCATIONS:
        body = main_text(soup(client.get(loc['href'])))
        phrases = STATUS['phrases']
        assert (phrases['open'] in body) != (phrases['closed'] in body), loc['title']
    # 월요일 정오에 열려 있는 매장(골든)에서 문구가 실제 글자와 같다
    loc = next(l for l in LOCATIONS if any(e['instant'] == DETAIL_INSTANT and e['status'] == 'open' for e in STATUS['grid'][l['slug']]))
    with freeze_time(DETAIL_INSTANT):
        assert STATUS['phrases']['open'] in main_text(soup(client.get(loc['href'])))


def test_unknown_location_urls(client):
    """없는 매장 주소와 홈 아래 실제 경로(/home/locations/)는 404, 목록과 상세는 200이다 — '메뉴·주소'가 그대로."""
    for url, status in PAGES['statuses'].items():
        assert client.get(url).status_code == status, url


@pytest.mark.browser
def test_browser_shows_hours_and_one_status_phrase_without_external_requests(bakery_server, page):
    """실제 브라우저로 매장 상세를 열면 영업시간 목록과 영업 상태 문구 하나가 보인다(외부 요청은 모두 차단) — '매장'."""
    loc = LOCATIONS[0]
    external = []

    def block_external(route):
        if route.request.url.startswith(bakery_server):
            route.continue_()
        else:
            external.append(route.request.url)
            route.abort()

    page.route('**/*', block_external)
    response = page.goto(bakery_server + loc['href'])
    assert response.status == 200
    page.wait_for_load_state('load')
    body = ' '.join(page.inner_text('main').split())
    assert 'Opening hours' in body and loc['detail']['hours_text'].split(' ')[0] in body
    phrases = STATUS['phrases']
    assert (phrases['open'] in body) != (phrases['closed'] in body)
    assert all('maps.googleapis.com' in u or 'google' in u for u in external), external
