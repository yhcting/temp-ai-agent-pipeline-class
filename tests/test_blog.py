"""블로그 기능 고정 (request.md '유지할 기능' > 블로그: 글 목록의 순서가 그대로이고, 태그를 누르면 그 태그의 글만 남는다).

기대값은 tests/golden/blog_*.json (tests/capture/blog.py 가 Wagtail 2.16 에서 캡처). 단언은 보이는 글자와 링크 목적지에만 건다.
"""
import pytest

from tests.helpers import load_golden, soup, text

INDEX = load_golden('blog_index.json')
TAGS = load_golden('blog_tags.json')
POSTS = load_golden('blog_posts.json')['posts']


def compact(s):
    """공백을 모두 지운 글자. 마크업이 바뀌어 줄바꿈·띄어쓰기 위치만 달라지는 것은 같은 글로 본다."""
    return ''.join(s.split())


def cards(s):
    """목록 카드에서 (제목, href, 요약, 글쓴이·날짜 줄)을 화면 순서대로 뽑는다."""
    out = []
    for li in s.select('.blog-list-item'):
        out.append({
            'title': text(li.select_one('.blog-list-title')),
            'href': li.find('a').get('href'),
            'summary': text(li.select_one('.text p')),
            'byline': text(li.select_one('.footer')),
        })
    return out


def tag_links(s):
    return [{'text': text(a), 'href': a.get('href')} for a in s.select('ul.blog-tags a')]


def messages(s):
    return [text(m) for m in s.select('ul.messages li')]


# ---------------------------------------------------------------- 글 목록

def test_index_lists_posts_in_same_order(client):
    """/blog/ 글 제목·링크 순서(최신 발행일 순)가 그대로다 — 블로그: 글 목록의 순서."""
    r = client.get('/blog/')
    assert r.status_code == INDEX['status'] == 200
    got = [(c['title'], c['href']) for c in cards(soup(r))]
    assert got == [(p['title'], p['href']) for p in INDEX['posts']]
    assert len(got) == 6


def test_index_cards_show_summary_date_and_authors(client):
    """목록 카드의 요약·날짜·글쓴이 줄이 그대로다 — 블로그: 글 목록."""
    got = cards(soup(client.get('/blog/')))
    assert got == INDEX['posts']


def test_index_heading_and_no_pagination(client):
    """/blog/ 제목·큰 제목이 그대로이고 쪽 나눔 없이 모든 글이 한 화면에 있다 — 블로그: 글 목록."""
    s = soup(client.get('/blog/'))
    assert text(s.find('title')) == INDEX['title']
    assert [text(h) for h in s.select('h1')] == INDEX['h1']
    assert bool(s.select('.pagination')) == INDEX['paginated'] is False
    assert messages(s) == INDEX['messages'] == []


def test_index_lists_tag_links(client):
    """/blog/ 위쪽 태그 목록(글자·링크 목적지·순서)이 그대로다 — 블로그: 태그를 누르면."""
    got = tag_links(soup(client.get('/blog/')))
    assert got == INDEX['tag_links']
    assert len(got) == 8


# ---------------------------------------------------------------- 태그 필터

def test_golden_tag_set_matches_database():
    """DB의 태그 전체가 캡처한 태그 목록과 같다(캡처 이후 태그가 늘거나 줄지 않았다) — 데이터."""
    from taggit.models import Tag

    assert {t.slug: t.name for t in Tag.objects.all()} == {k: v['name'] for k, v in TAGS['tags'].items()}


@pytest.mark.parametrize('slug', list(TAGS['tags']))
def test_tag_page_shows_only_that_tags_posts(client, slug):
    """태그 쪽(/blog/tags/<태그>/)에 그 태그의 글만, 캡처한 순서대로 남는다 — 블로그: 태그를 누르면 그 태그의 글만."""
    want = TAGS['tags'][slug]
    r = client.get('/blog/tags/%s/' % slug)
    s = soup(r)
    assert r.status_code == want['status'] == 200
    got = cards(s)
    assert [(c['title'], c['href']) for c in got] == [(p['title'], p['href']) for p in want['posts']]
    assert got == want['posts']  # 카드 안 요약·날짜·글쓴이도 그대로
    assert [text(h) for h in s.select('h1')] == want['h1']
    assert tag_links(s) == want['tag_links']
    assert text(s.select_one('.outline').parent) == want['viewing']
    assert ('Oh, snap' in text(s)) == want['empty_notice']


def test_tag_pages_agree_with_post_detail_tags(client):
    """어느 태그 쪽에 있는 글은 그 글 상세의 태그에도 그 태그가 있고, 그 반대도 같다(필터와 상세가 서로 맞는다) — 블로그: 태그 필터."""
    for slug in TAGS['tags']:
        r = client.get('/blog/tags/%s/' % slug)
        listed = {c['href'] for c in cards(soup(r))}
        # 상세 페이지를 실제로 열어 그 글에 붙은 태그를 읽는다
        tagged = set()
        for href in (p['href'] for p in INDEX['posts']):
            s = soup(client.get(href))
            if slug in {a.get('href').rstrip('/').rsplit('/', 1)[-1] for a in s.select('a.btn-sm')}:
                tagged.add(href)
        assert listed == tagged, slug


def test_tag_pages_cover_every_index_post(client):
    """태그가 붙은 글은 어느 태그 쪽에서든 목록(/blog/)에 있는 글이고, 모든 글이 적어도 한 태그 쪽에 나온다 — 블로그: 태그 필터."""
    index_hrefs = {p['href'] for p in INDEX['posts']}
    seen = set()
    for slug in TAGS['tags']:
        hrefs = {c['href'] for c in cards(soup(client.get('/blog/tags/%s/' % slug)))}
        assert hrefs <= index_hrefs
        seen |= hrefs
    assert seen == index_hrefs


@pytest.mark.parametrize('name', list(TAGS['odd_paths']))
def test_unusual_tag_urls_behave_as_before(client, name):
    """없는 태그·대문자 태그·태그 없는 주소·슬래시 없는 주소·잘못된 주소가 지금처럼 동작한다(이동 위치·안내 문구·404) — 블로그: 태그."""
    want = TAGS['odd_paths'][name]
    r = client.get(want['url'], follow=True)  # 한 번만 요청한다(안내 메시지가 쿠키로 쌓이므로)
    assert r.status_code == want['final_status']
    assert [list(x) for x in r.redirect_chain] == want['redirect_chain']
    if want['location']:  # 첫 응답의 이동 위치·상태 코드는 이동 사슬의 첫 칸이다
        assert list(r.redirect_chain[0]) == [want['location'], want['status']]
    else:
        assert r.status_code == want['status']
    s = soup(r)
    assert [c['title'] for c in cards(s)] == want['final_posts']
    assert messages(s) == want['final_messages']


# ---------------------------------------------------------------- 태그를 누르는 경로

def test_clicking_tag_links_on_index_filters_posts(client):
    """/blog/ 의 태그 링크마다 href 를 따라가면 그 태그의 글만 남는다 — 블로그: 태그를 누르면 그 태그의 글만 남는다."""
    links = tag_links(soup(client.get('/blog/')))
    assert links
    for link in links:
        want = TAGS['click_results'][link['href']]
        r = client.get(link['href'], follow=True)
        assert r.status_code == want['status'] == 200
        assert [list(x) for x in r.redirect_chain] == want['redirect_chain']
        s = soup(r)
        assert [c['title'] for c in cards(s)] == want['posts']
        assert text(s.select_one('.outline').parent) == want['viewing']
        assert link['text'] in want['viewing']  # 누른 태그 이름이 안내 문구에 있다


@pytest.mark.parametrize('href', list(POSTS))
def test_clicking_tag_links_on_post_page_filters_posts(client, href):
    """글 상세의 태그 단추마다 href 를 따라가면 그 태그의 글만 남고 그 글도 거기 있다 — 블로그: 태그를 누르면."""
    s = soup(client.get(href))
    links = [(text(a), a.get('href')) for a in s.select('a.btn-sm')]
    assert links
    title = POSTS[href]['h1'][0]
    for name, link in links:
        want = TAGS['click_results'][link]
        r = client.get(link, follow=True)
        assert r.status_code == 200
        shown = [c['title'] for c in cards(soup(r))]
        assert shown == want['posts']
        assert title in shown
        assert name in want['viewing']


# ---------------------------------------------------------------- 글 상세

@pytest.mark.parametrize('href', list(POSTS))
def test_post_page_shows_title_authors_date_tags_body(client, href):
    """글 상세에 제목·소개·글쓴이·날짜·태그(링크)·본문 글자가 그대로 보인다 — 블로그: 글 상세."""
    want = POSTS[href]
    r = client.get(href)
    assert r.status_code == want['status'] == 200
    s = soup(r)
    assert text(s.find('title')) == want['title_tag']
    assert [text(h) for h in s.select('h1')] == want['h1']
    assert text(s.select_one('p.intro')) == want['intro']
    assert [text(a) for a in s.select('.blog-avatars .author')] == want['authors']
    assert text(s.select_one('.blog-byline')) == want['date']
    assert [{'text': text(a), 'href': a.get('href')} for a in s.select('a.btn-sm')] == want['tags']
    assert [text(x) for x in s.select('.breadcrumb li')] == want['breadcrumb']
    body = s.select_one('.blog-meta').parent
    assert [text(h) for h in body.select('h2,h3,h4')] == want['headings']
    assert compact(text(body)) == compact(want['body_text'])
