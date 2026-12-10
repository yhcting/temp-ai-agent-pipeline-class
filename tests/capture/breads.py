"""빵 골든 캡처: python -m tests.capture.breads  (저장소 루트, legacy 환경)

현재 사이트(Wagtail 2.16)를 실제로 요청해 tests/golden/breads_table.json 을 만든다.
"""
from tests.capture._env import client, env_info
from tests.helpers import save_golden, soup, text
from tests._breads_extract import extract_detail, extract_list, extract_pagination, strip_src

from bakerydemo.breads.models import BreadPage, BreadsIndexPage

c = client()

index_page = BreadsIndexPage.objects.get()
db_breads = list(BreadPage.objects.live().descendant_of(index_page).order_by('-first_published_at'))
by_title = {b.title: b for b in db_breads}

response = c.get('/breads/')
assert response.status_code == 200
s = soup(response)
items = extract_list(s)
for item in items:
    item['img'] = strip_src(item['img'])
index = {
    'document_title': text(s.find('title')),
    'h1': text(s.find('main').find('h1')),
    'introduction': text(s.find('main').find('p')),
    'items': items,
}

rows = []
for item in items:
    b = by_title[item['title']]
    r = c.get(item['href'])
    assert r.status_code == 200, item['href']
    detail = extract_detail(soup(r))
    for img in detail['imgs']:
        img.pop('src')
    rows.append({
        'slug': item['href'].strip('/').split('/')[-1],
        'href': item['href'],
        'title': item['title'],
        'origin': detail['origin'],
        'type': detail['type'],
        'db_origin': b.origin.title if b.origin else None,
        'db_type': b.bread_type.title if b.bread_type else None,
        'detail': detail,
    })
assert [r['title'] for r in rows] == [b.title for b in db_breads]

queries = {}
for q in ['', '?page=1', '?page=2', '?page=0', '?page=-1', '?page=abc', '?page=1&page=2',
          '?origin=Japan', '?type=Flatbread', '?bread_type=1', '?country=1']:
    r = c.get('/breads/' + q)
    queries[q] = {
        'status': r.status_code,
        'titles': [i['title'] for i in extract_list(soup(r))],
        'pagination': extract_pagination(soup(r)),
    }

statuses = {}
for u in ['/breads/', '/home/breads/', '/breads/nonexistent-bread/', '/breads/bolani/']:
    statuses[u] = c.get(u).status_code

save_golden('breads_table.json', {
    'env': env_info(),
    'captured_with': 'python -m tests.capture.breads',
    'count': len(rows),
    'index': index,
    'rows': rows,
    'queries': queries,
    'statuses': statuses,
})
print('saved', len(rows), 'rows')
