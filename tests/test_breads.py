"""빵(breads) 영역: 빵마다 원산지(origin)와 종류(type)가 보인다 — request.md "유지할 기능"의 '빵' 항목.

기대값은 tests/golden/breads_table.json (python -m tests.capture.breads 가 Wagtail 2.16 사이트에서 캡처).
단언은 보이는 글자·링크 목적지·이미지 alt/크기에만 건다. 이미지 URL의 파일명은 렌디션 이름 규칙에 따라
달라질 수 있으므로 고정하지 않고 "그 URL이 200이고 알려진 크기의 그림인지"만 본다.
"""
import pytest

from tests._breads_extract import (
    check_image_served, extract_detail, extract_list, extract_pagination, strip_src,
)
from tests.helpers import load_golden, soup, text

GOLDEN = load_golden('breads_table.json')
ROWS = GOLDEN['rows']


# ---- 테스트 ----

def test_db_bread_origin_and_type_match_golden():
    """DB의 빵 11개(제목·원산지·종류)가 골든과 같다 — 빵마다 원산지와 종류 데이터가 그대로."""
    from bakerydemo.breads.models import BreadPage, BreadsIndexPage

    index = BreadsIndexPage.objects.get()
    breads = BreadPage.objects.live().descendant_of(index).order_by('-first_published_at')
    actual = [[b.title, b.origin.title if b.origin else None, b.bread_type.title if b.bread_type else None] for b in breads]
    assert actual == [[r['title'], r['db_origin'], r['db_type']] for r in ROWS]
    assert len(actual) == GOLDEN['count'] == 11


def test_index_lists_every_bread_in_order_with_origin_and_type(client):
    """/breads/ 가 빵 11개를 골든 순서로, 제목·링크·원산지·종류·그림 alt/크기와 함께 보여 준다 — '빵: 원산지와 종류'."""
    response = client.get('/breads/')
    assert response.status_code == 200
    s = soup(response)
    assert text(s.find('title')) == GOLDEN['index']['document_title']
    assert text(s.find('main').find('h1')) == GOLDEN['index']['h1']
    assert text(s.find('main').find('p')) == GOLDEN['index']['introduction']
    items = extract_list(s)
    for item in items:
        item['img'] = strip_src(item['img'])
    assert items == GOLDEN['index']['items']
    assert [i['title'] for i in items] == [r['title'] for r in ROWS]


@pytest.mark.parametrize('row', ROWS, ids=[r['slug'] for r in ROWS])
def test_detail_shows_origin_type_and_info(client, row):
    """빵 상세가 제목·소개·원산지·종류·재료·그림 alt/크기를 골든대로 보여 준다 — '빵: 원산지와 종류'."""
    response = client.get(row['href'])
    assert response.status_code == 200
    detail = extract_detail(soup(response))
    for img in detail['imgs']:
        img.pop('src')
    assert detail == row['detail']
    assert detail['origin'] == row['origin']
    assert detail['type'] == row['type']


@pytest.mark.parametrize('row', ROWS, ids=[r['slug'] for r in ROWS])
def test_list_item_and_detail_agree_on_origin_and_type(client, row):
    """목록 항목과 상세 페이지가 같은 원산지·종류를 보여 준다 — '빵: 원산지와 종류'."""
    item = next(i for i in extract_list(soup(client.get('/breads/'))) if i['href'] == row['href'])
    detail = extract_detail(soup(client.get(row['href'])))
    assert (item['title'], item['origin'], item['type']) == (detail['h1'], detail['origin'], detail['type'])
    assert (item['title'], item['origin'], item['type']) == (row['title'], row['origin'], row['type'])


def test_index_images_are_generated_and_served(client):
    """/breads/ 의 빵 그림 11장이 모두 200으로 열리고 태그에 적힌 크기의 그림이다(렌디션 생성 실패 감지) — '빵'."""
    items = extract_list(soup(client.get('/breads/')))
    assert len(items) == GOLDEN['count']
    for item in items:
        check_image_served(client, item['img'])


@pytest.mark.parametrize('row', ROWS, ids=[r['slug'] for r in ROWS])
def test_detail_images_are_generated_and_served(client, row):
    """빵 상세의 그림 태그가 있고 그 URL이 200이며 태그의 크기와 같은 그림이다(렌디션 생성 실패 감지) — '빵'."""
    detail = extract_detail(soup(client.get(row['href'])))
    assert len(detail['imgs']) == len(row['detail']['imgs']) >= 1
    for img in detail['imgs']:
        check_image_served(client, img)


def test_index_pagination_and_unknown_query_parameters(client):
    """12개씩 끊는 목록: 11개라 한 쪽뿐이고, 범위 밖·잘못된 page 와 원산지/종류 필터 시도는 모두 같은 목록이다 — '빵'."""
    for query, expected in GOLDEN['queries'].items():
        response = client.get('/breads/' + query)
        assert response.status_code == expected['status'], query
        s = soup(response)
        assert [i['title'] for i in extract_list(s)] == expected['titles'], query
        assert extract_pagination(s) == expected['pagination'], query


def test_unknown_bread_urls_are_404(client):
    """없는 빵 주소와 홈 아래 실제 경로(/home/breads/)는 404다 — '메뉴·주소'가 바뀌지 않았다는 신호."""
    for url, status in GOLDEN['statuses'].items():
        assert client.get(url).status_code == status, url


@pytest.mark.browser
def test_browser_shows_origin_type_and_loads_images(bakery_server, page):
    """실제 브라우저로 빵 상세를 열면 원산지·종류 글자가 보이고 그림이 모두 불러와진다 — '빵: 원산지와 종류'."""
    row = ROWS[0]
    response = page.goto(bakery_server + row['href'])
    assert response.status == 200
    body = page.inner_text('main')
    assert row['title'] in body and row['origin'].split()[0] in body and row['type'] in body
    page.wait_for_load_state('load')
    widths = page.eval_on_selector_all('main img', 'els => els.map(e => e.naturalWidth)')
    assert widths and all(w > 0 for w in widths)

    page.goto(bakery_server + '/breads/')
    page.wait_for_load_state('load')
    widths = page.eval_on_selector_all('main img', 'els => els.map(e => e.naturalWidth)')
    assert len(widths) == GOLDEN['count'] and all(w > 0 for w in widths)
