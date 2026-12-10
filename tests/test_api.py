"""외부 연동 API(/api/v2/) 특성화 테스트. request.md "유지할 기능" 중 "외부 연동 API: /api/v2/pages/ 응답의 항목 이름과 값이 그대로다".

기대값은 전부 tests/golden/api_*.json 이다(python -m tests.capture.api 로 Wagtail 2.16에서 캡처).
각 골든 항목은 {method, url, status, content_type, body}를 담고 있고, 테스트는 같은 요청을 다시 보내
상태 코드·Content-Type·파싱한 JSON 본문 전체(items 배열은 순서까지)가 정규화 없이 같은지 본다.
키 순서는 비교하지 않는다(파싱한 값 기준).
"""
import json
import re

import pytest

from tests.helpers import load_golden


def cases(filename):
    """골든 파일의 모든 요청을 pytest 인자로 만든다. 테스트 이름은 '메서드 URL'."""
    return [pytest.param(case, id=name) for name, case in load_golden(filename)['cases'].items()]


def replay(client, case):
    """골든에 적힌 요청을 그대로 보내고, 상태·헤더·본문이 골든과 같은지 확인한다."""
    response = getattr(client, case['method'].lower())(case['url'])
    assert response.status_code == case['status']
    if 'location' in case:
        assert response['Location'] == case['location']
    if 'content_type' in case:
        assert response['Content-Type'] == case['content_type']
    if 'body' in case:
        assert json.loads(response.content.decode('utf-8')) == case['body']
    if case.get('body_empty'):
        assert response.content == b''
    return response


@pytest.mark.parametrize('case', cases('api_pages_list.json'))
def test_pages_list(client, case):
    """/api/v2/pages/ 목록(기본값·limit/offset·type·fields·order)의 상태·항목 이름과 값·순서가 그대로다. (외부 연동 API)"""
    replay(client, case)


def is_relevance_ordered(case):
    """search가 있고 order가 없는 요청 — 항목 순서가 검색 백엔드의 관련도 순위에 달려 있다."""
    url = case['url']
    return 'search=' in url and 'order=' not in url and case['status'] == 200 and case['body']['items']


def replay_search_without_ranking(client, case):
    """관련도 순위는 검색 백엔드·토크나이저가 바뀌면 정당하게 달라질 수 있다(사용자 결정, 2026-12-10).

    그래서 순서는 비교하지 않는다. 그 밖의 모든 것은 그대로여야 한다:
    - 상태·Content-Type·최상위 키·meta(total_count)
    - limit/offset이 없으면 항목 전체의 내용(id로 정렬해 비교) — 어떤 글이 검색되는지가 그대로다
    - limit/offset이 있으면 항목 수와, 돌려준 항목 각각이 골든에 있는 어떤 항목과 같은 키 집합을 가진다
    """
    response = getattr(client, case['method'].lower())(case['url'])
    assert response.status_code == case['status']
    assert response['Content-Type'] == case['content_type']
    body = json.loads(response.content.decode('utf-8'))
    golden = case['body']
    assert body.keys() == golden.keys()
    assert body['meta'] == golden['meta']
    assert len(body['items']) == len(golden['items'])
    if 'limit=' in case['url'] or 'offset=' in case['url']:
        golden_keys = {frozenset(item) for item in golden['items']}
        assert all(frozenset(item) in golden_keys for item in body['items'])
    else:
        by_id = lambda items: sorted(items, key=lambda item: item['id'])  # noqa: E731
        assert by_id(body['items']) == by_id(golden['items'])


@pytest.mark.parametrize('case', cases('api_pages_filters.json'))
def test_pages_filters_and_search(client, case):
    """/api/v2/pages/ 의 search·slug·id·show_in_menus·child_of·descendant_of 등 필터 결과가 그대로다. 검색 관련도 순위만 예외. (외부 연동 API)"""
    if is_relevance_ordered(case):
        replay_search_without_ranking(client, case)
    else:
        replay(client, case)


@pytest.mark.parametrize('case', cases('api_pages_detail.json'))
def test_pages_detail(client, case):
    """/api/v2/pages/<id>/ 상세(모든 페이지 타입, parent 포함)와 없는 id의 응답이 그대로다. (외부 연동 API)"""
    replay(client, case)


@pytest.mark.parametrize('case', cases('api_images.json'))
def test_images(client, case):
    """/api/v2/images/ 목록과 이미지 37개 상세의 항목 이름과 값(download_url 포함)이 그대로다. 검색 관련도 순위만 예외. (외부 연동 API)"""
    if is_relevance_ordered(case):
        replay_search_without_ranking(client, case)
    else:
        replay(client, case)


@pytest.mark.parametrize('case', cases('api_documents.json'))
def test_documents(client, case):
    """/api/v2/documents/ 는 문서가 0개인 빈 목록이고 없는 문서는 404 JSON이다. (외부 연동 API)"""
    replay(client, case)


@pytest.mark.parametrize('case', cases('api_errors.json'))
def test_error_responses(client, case):
    """잘못된 쿼리 파라미터에 대한 상태 코드와 {"message": ...} 오류 본문이 그대로다. (외부 연동 API)"""
    replay(client, case)


@pytest.mark.parametrize('case', cases('api_methods.json'))
def test_methods_redirects_and_find(client, case):
    """GET 외 메서드(405 JSON), 슬래시 없는 주소(301), find 엔드포인트(302/404)의 응답이 그대로다. (외부 연동 API)"""
    replay(client, case)


def golden_detail_ids(filename, kind):
    """골든에 상세 응답이 있는 id 전부(없는 id의 404는 제외)."""
    pattern = re.compile(rf'^/api/v2/{kind}/(\d+)/$')
    return {int(pattern.match(c['url']).group(1)) for c in load_golden(filename)['cases'].values()
            if pattern.match(c['url']) and c['status'] == 200}


def walk(client, base):
    """limit=20 으로 끝까지 넘기며 모든 항목을 모은다."""
    items, offset = [], 0
    while True:
        body = client.get(f'{base}?limit=20&offset={offset}').json()
        items += body['items']
        offset += 20
        if offset >= body['meta']['total_count']:
            return body['meta']['total_count'], items


def test_pages_walk_agrees_with_detail(client):
    """목록을 끝까지 넘겨 얻은 모든 항목이 상세 응답과 id·제목·meta 값이 일치하고 빠지거나 겹치는 것이 없다. (외부 연동 API)"""
    total, items = walk(client, '/api/v2/pages/')
    ids = [item['id'] for item in items]
    assert total == len(ids) == len(set(ids))
    assert set(ids) == golden_detail_ids('api_pages_detail.json', 'pages')
    for item in items:
        detail = client.get(f"/api/v2/pages/{item['id']}/").json()
        assert detail['id'] == item['id'] and detail['title'] == item['title']
        for key, value in item['meta'].items():
            assert detail['meta'][key] == value, (item['id'], key)


def test_images_walk_agrees_with_detail(client):
    """이미지 목록을 끝까지 넘겨 얻은 항목이 상세 응답과 일치하고 빠지거나 겹치는 것이 없다. (외부 연동 API)"""
    total, items = walk(client, '/api/v2/images/')
    ids = [item['id'] for item in items]
    assert total == len(ids) == len(set(ids))
    assert set(ids) == golden_detail_ids('api_images.json', 'images')
    for item in items:
        detail = client.get(f"/api/v2/images/{item['id']}/").json()
        assert detail['id'] == item['id'] and detail['title'] == item['title']
        for key, value in item['meta'].items():
            assert detail['meta'][key] == value, (item['id'], key)


def test_random_order_is_a_shuffle_of_the_same_items(client):
    """?order=random 은 순서만 무작위이고 항목 모양·값은 기본 목록과 같다(총 수 30, 20개씩). (외부 연동 API)"""
    golden = load_golden('api_pages_list.json')['cases']
    by_id = {}
    for url in ('/api/v2/pages/?limit=20', '/api/v2/pages/?limit=20&offset=20'):
        for item in golden[f'GET {url}']['body']['items']:
            by_id[item['id']] = item
    response = client.get('/api/v2/pages/?order=random&limit=20')
    assert response.status_code == 200
    assert response['Content-Type'] == 'application/json'
    body = response.json()
    assert body['meta'] == {'total_count': len(by_id)}
    assert len(body['items']) == 20
    assert len({item['id'] for item in body['items']}) == 20
    for item in body['items']:
        assert item == by_id[item['id']]
