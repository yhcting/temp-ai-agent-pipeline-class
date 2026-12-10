"""매장 골든 캡처: python -m tests.capture.locations  (저장소 루트, legacy 환경)

현재 사이트(Wagtail 2.16)를 실제로 요청해 tests/golden/locations_*.json 을 만든다.
영업 상태는 '지금 시각'에 의존하므로 freezegun 으로 시각을 고정해 요청한다.
"""
import datetime
import io

from freezegun import freeze_time
from PIL import Image as PILImage

from tests._locations_extract import (
    CLOSED_PHRASE, OPEN_PHRASE, extract_breadcrumb, extract_detail, extract_index, instants_for, status_of,
)
from tests.capture._env import client, env_info
from tests.helpers import save_golden, soup, text

from bakerydemo.locations.models import LocationPage, LocationsIndexPage
from django.conf import settings

c = client()
KEY = settings.GOOGLE_MAP_API_KEY


def image_size(url):
    r = c.get(url)
    assert r.status_code == 200, url
    return list(PILImage.open(io.BytesIO(b''.join(r.streaming_content))).size)


# ---- 목록과 상세(시각과 무관한 부분) ----
index_resp = c.get('/locations/')
assert index_resp.status_code == 200
s = soup(index_resp)
index_items = extract_index(s)
for it in index_items:
    it['img']['fetched_size'] = image_size(it['img'].pop('src'))
index = {
    'document_title': text(s.find('title')),
    'h1': text(s.find('main').find('h1')),
    'introduction': text(s.find('main').find('p')),
    'items': index_items,
    'breadcrumb': extract_breadcrumb(s),
}


db_pages = {p.title: p for p in LocationPage.objects.live().descendant_of(LocationsIndexPage.objects.get())}
locations = []
with freeze_time('2024-01-01 12:00:00'):
    for it in index_items:
        r = c.get(it['href'])
        assert r.status_code == 200, it['href']
        ds = soup(r)
        detail = extract_detail(ds, KEY)
        detail['hero_fetched_size'] = image_size(detail.pop('hero_url'))
        p = db_pages[it['title']]
        locations.append({
            'slug': it['href'].strip('/').split('/')[-1],
            'href': it['href'],
            'title': it['title'],
            'detail': detail,
            'db_hours': [
                [h.day, h.opening_time.isoformat() if h.opening_time else None,
                 h.closing_time.isoformat() if h.closing_time else None, bool(h.closed)]
                for h in p.hours_of_operation.all().order_by('sort_order', 'id')
            ],
            'db_lat_long': p.lat_long,
        })
assert [l['title'] for l in locations] == [i['title'] for i in index_items]

save_golden('locations_pages.json', {
    'env': env_info(),
    'captured_with': 'python -m tests.capture.locations',
    'index': index,
    'locations': locations,
    'statuses': {u: c.get(u).status_code for u in ['/locations/', '/locations/new-york/', '/locations/nonexistent/', '/home/locations/']},
})

# ---- 영업 상태: 매장마다 시각을 고정해 요청한다(시각은 그 매장의 영업시간 경계에서 고른다) ----
grid = {}
with freeze_time('2024-01-01T12:00:00') as frozen:
    for loc in locations:
        entries = []
        for label, instant in instants_for(loc['db_hours']):
            frozen.move_to(instant)
            r = c.get(loc['href'])
            assert r.status_code == 200
            entries.append({
                'instant': instant,
                'weekday': datetime.datetime.fromisoformat(instant).strftime('%A'),
                'label': label,
                'status': status_of(soup(r)),
            })
        grid[loc['slug']] = entries

save_golden('locations_status.json', {
    'env': env_info(),
    'captured_with': 'python -m tests.capture.locations',
    'time_model': (
        '시각은 freezegun.freeze_time(<instant>) 로 고정한다(tz_offset=0). instant 는 시간대 표시가 없는 벽시계 값이고 '
        'UTC 로 읽어도 같다: LocationPage.is_open 이 datetime.now()(시간대 없는 현지 시각)를 쓰고, '
        'settings.TIME_ZONE=UTC, USE_TZ=True 이다. freezegun 아래에서는 호스트의 시간대와 상관없이 now() 가 instant 와 같다.'
    ),
    'timezone_settings': {'TIME_ZONE': settings.TIME_ZONE, 'USE_TZ': settings.USE_TZ},
    'phrases': {'open': OPEN_PHRASE, 'closed': CLOSED_PHRASE},
    'grid': grid,
})
print('saved', len(locations), 'locations,', sum(len(v) for v in grid.values()), 'checks')
