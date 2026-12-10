"""검색 기능 고정 (request.md '유지할 기능' > 검색: 검색하면 맞는 글 · 빵 · 매장이 나온다).

기대값은 tests/golden/search_queries.json (tests/capture/search.py 가 Wagtail 2.16, DB 검색 백엔드로 캡처).
검색 요청 파라미터는 `q`(헤더 검색창 input name). 결과 순서는 관련도가 아니라 페이지 트리 순서(빵 -> 매장 -> 블로그)로
고정돼 있어(검색 뷰가 id 목록으로 Page를 다시 조회한다) 순서까지 단언한다.
공백뿐인 쿼리(q='  ')는 현재 서버 오류(500)여서 고정하지 않았다(notes/step-1-parts/search.md 참고).
"""
import pytest

from tests.helpers import load_golden, soup, text

GOLDEN = load_golden('search_queries.json')
BY_GROUP = {}
for _e in GOLDEN['queries']:
    BY_GROUP.setdefault(_e['group'], []).append(_e)


def compact(s):
    """공백을 모두 지운 글자. 마크업이 바뀌어 띄어쓰기 위치만 달라지는 것은 같은 글로 본다."""
    return ''.join(s.split())


def snapshot(r):
    s = soup(r)
    results = []
    for li in s.select('.col-md-8 ul > li'):
        h4 = li.find('h4')
        a = h4.find('a')
        results.append({
            'label': text(h4).replace(text(a), '').strip(),
            'title': text(a),
            'href': a.get('href'),
            'li_text': text(li),
        })
    return {
        'status': r.status_code,
        'title': text(s.find('title')),
        'h1': [text(h) for h in s.select('h1')],
        'col_text': text(s.select_one('.col-md-8')),
        'results': results,
        'paginated': bool(s.select('.pagination')),
    }


def assert_same(got, want):
    """캡처한 화면과 같은 것이 보이는지: 상태, 제목, 큰 제목, 안내 문구, 결과(종류 표시·제목·링크·순서)."""
    assert got['status'] == want['status']
    assert got['title'] == want['title']
    assert got['h1'] == want['h1']
    assert [(x['label'], x['title'], x['href']) for x in got['results']] == \
        [(x['label'], x['title'], x['href']) for x in want['results']]
    assert [compact(x['li_text']) for x in got['results']] == [compact(x['li_text']) for x in want['results']]
    assert compact(got['col_text']) == compact(want['col_text'])
    assert got['paginated'] == want['paginated']


def run(client, params):
    return snapshot(client.get('/search/', params))


def ids(group):
    return [str(e['params']) for e in BY_GROUP[group]]


# ---------------------------------------------------------------- 종류별 / 섞임 / 대소문자

@pytest.mark.parametrize('want', BY_GROUP['by_type'], ids=ids('by_type'))
def test_single_type_word_finds_that_page(client, want):
    """글·빵·매장 중 한 종류만 잡는 단어는 그 페이지(제목·종류 표시·링크)만 나온다 — 검색."""
    assert_same(run(client, want['params']), want)


def test_each_page_type_is_found_by_some_query():
    """캡처한 단일 종류 쿼리가 글('Blog post:')·빵('Bread')·매장('Location:') 세 종류를 모두 포함한다 — 검색(글·빵·매장)."""
    labels = {x['label'] for e in BY_GROUP['by_type'] for x in e['results']}
    assert labels == {'Blog post:', 'Bread', 'Location:'}


@pytest.mark.parametrize('want', BY_GROUP['mixed'], ids=ids('mixed'))
def test_word_matching_several_types_lists_all_in_order(client, want):
    """여러 종류에 걸리는 단어는 글·빵·매장 결과가 모두, 캡처한 순서로 나온다 — 검색."""
    assert_same(run(client, want['params']), want)


def test_mixed_queries_really_mix_types():
    """섞임 쿼리 중 빵+글, 매장+글이 섞이는 것이 있다(캡처 자체 점검) — 검색."""
    kinds = [{x['label'] for x in e['results']} for e in BY_GROUP['mixed']]
    assert any({'Bread', 'Blog post:'} <= k for k in kinds)
    assert any({'Location:', 'Blog post:'} <= k for k in kinds)


@pytest.mark.parametrize('want', BY_GROUP['case'], ids=ids('case'))
def test_search_ignores_letter_case(client, want):
    """대문자·소문자·섞어 쓴 쿼리가 캡처한 결과와 같다 — 검색(대소문자)."""
    assert_same(run(client, want['params']), want)


def test_case_variants_give_same_results_as_lowercase(client):
    """같은 단어를 대문자·소문자·첫 글자 대문자로 검색해도 결과 목록이 같다 — 검색(대소문자)."""
    results = {q: [(x['title'], x['href']) for x in run(client, {'q': q})['results']] for q in ('bread', 'Bread', 'BREAD')}
    assert results['bread'] == results['Bread'] == results['BREAD']
    assert results['bread']


# ---------------------------------------------------------------- 결과 없음 / 빈 쿼리

@pytest.mark.parametrize('want', BY_GROUP['no_result'], ids=ids('no_result'))
def test_query_without_match_says_no_results(client, want):
    """맞는 것이 없는 쿼리는 200과 '결과 없음' 안내가 나오고 결과 항목이 없다 — 검색(결과 없는 단어)."""
    got = run(client, want['params'])
    assert_same(got, want)
    assert got['results'] == []
    assert 'No results found' in got['col_text']


@pytest.mark.parametrize('want', BY_GROUP['empty'], ids=ids('empty'))
def test_empty_query_asks_for_a_search(client, want):
    """빈 쿼리·쿼리 없음·이름이 다른 파라미터(query)는 '검색하지 않았다' 안내가 나오고 결과가 없다 — 검색(빈 쿼리)."""
    got = run(client, want['params'])
    assert_same(got, want)
    assert got['results'] == []
    assert 'You didn' in got['col_text'] and 'search for anything' in got['col_text']


@pytest.mark.parametrize('want', BY_GROUP['engine_sensitive'], ids=ids('engine_sensitive'))
def test_unusual_queries_behave_as_before(client, want):
    """악센트(Höfn/hofn)·따옴표·와일드카드·기호 쿼리의 결과가 지금과 같다(검색 엔진 구현에 가장 민감한 묶음) — 검색."""
    assert_same(run(client, want['params']), want)


# ---------------------------------------------------------------- 쪽 번호

@pytest.mark.parametrize('want', GOLDEN['page_param'], ids=[e['page'] for e in GOLDEN['page_param']])
def test_page_parameter_never_leaves_results(client, want):
    """결과가 한 쪽뿐이어서 page=2·999·0·-1·abc 도 같은 결과를 보여 준다(빈 화면·오류가 없다) — 검색(쪽 나눔)."""
    got = snapshot(client.get('/search/', {'q': 'iceland', 'page': want['page']}))
    assert_same(got, want)
    assert len(got['results']) == len(GOLDEN['page_param'][0]['results']) > 0


# ---------------------------------------------------------------- 링크를 따라가기 / 검색창

@pytest.mark.parametrize('q', ['bread', 'iceland'])
def test_result_links_lead_to_pages_with_that_title(client, q):
    """결과의 링크마다 따라가면 200이고 그 페이지 큰 제목이 결과의 제목이다 — 검색(맞는 글·빵·매장이 나온다)."""
    want = next(e for e in BY_GROUP['mixed'] if e['params'] == {'q': q})
    assert want['results']
    live = run(client, {'q': q})['results']
    assert [x['href'] for x in live] == [x['href'] for x in want['results']]
    for item in live:
        r = client.get(item['href'])
        assert r.status_code == 200
        assert item['title'] in [text(h) for h in soup(r).select('h1')], item['href']


def test_header_search_form_submits_to_search_results(client):
    """홈 헤더 검색창 폼(action·입력 이름)대로 제출하면 /search/ 로 가서 결과가 나온다 — 검색."""
    form = soup(client.get('/')).select_one('form.search')
    want_form = GOLDEN['form']
    assert (form.get('action'), form.get('method'), form.find('input').get('name')) == \
        (want_form['action'], want_form['method'], want_form['input_name'])
    r = client.get(form.get('action'), {form.find('input').get('name'): 'bagel'}, follow=True)
    want = GOLDEN['form_click']
    assert [list(x) for x in r.redirect_chain] == want['redirect_chain']
    assert_same(snapshot(r), want)


@pytest.mark.browser
def test_browser_typing_in_header_search_shows_results(bakery_server, page):
    """브라우저에서 헤더 검색창에 쓰고 Enter 를 누르면 /search/ 결과 화면이 뜬다 — 검색."""
    want = GOLDEN['form_click']
    page.set_viewport_size({'width': 1280, 'height': 800})
    page.goto(bakery_server + '/')
    box = page.locator('form.search input[name=%s]' % GOLDEN['form']['input_name'])
    box.fill('bagel')
    box.press('Enter')
    page.wait_for_url('**/search/?q=bagel')
    links = page.locator('.col-md-8 li h4 a')
    assert links.all_inner_texts() == [x['title'] for x in want['results']]
    assert [a.get_attribute('href') for a in links.all()] == [x['href'] for x in want['results']]
