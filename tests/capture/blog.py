"""블로그 골든 캡처. 실행: python -m tests.capture.blog  (저장소 루트, legacy 환경, 1단계에서 1회)

저장: tests/golden/blog_index.json, blog_tags.json, blog_posts.json
현재 사이트(Wagtail 2.16)를 실제로 요청해 보이는 것(글자·링크 목적지)만 뽑는다.
"""
from tests.capture._env import client, env_info

from tests.helpers import save_golden, soup, text


def listing(s):
    """글 목록 카드에서 보이는 것을 화면 순서대로 뽑는다."""
    items = []
    for li in s.select('.blog-list-item'):
        a = li.find('a')
        items.append({
            'title': text(li.select_one('.blog-list-title')),
            'href': a.get('href'),
            'summary': text(li.select_one('.text p')),
            'byline': text(li.select_one('.footer')),
        })
    return items


def tag_links(s):
    return [{'text': text(a), 'href': a.get('href')} for a in s.select('ul.blog-tags a')]


def main():
    from taggit.models import Tag
    from bakerydemo.blog.models import BlogPageTag

    c = client()
    env = env_info()

    # --- 목록 ---
    r = c.get('/blog/')
    s = soup(r)
    index = {
        'env': env,
        'status': r.status_code,
        'title': text(s.find('title')),
        'h1': [text(h) for h in s.select('h1')],
        'posts': listing(s),
        'tag_links': tag_links(s),
        'paginated': bool(s.select('.pagination')),
        'messages': [text(m) for m in s.select('ul.messages li')],
    }
    save_golden('blog_index.json', index)

    # --- 태그 필터: DB에 있는 모든 태그 (글에 안 붙은 태그 포함) ---
    used = set(BlogPageTag.objects.values_list('tag__slug', flat=True))
    tags = {}
    for t in Tag.objects.order_by('id'):
        r = c.get('/blog/tags/%s/' % t.slug)
        s = soup(r)
        tags[t.slug] = {
            'name': t.name,
            'used_by_blog_posts': t.slug in used,
            'status': r.status_code,
            'title': text(s.find('title')),
            'h1': [text(h) for h in s.select('h1')],
            'viewing': text(s.select_one('.outline').parent) if s.select_one('.outline') else None,
            'posts': listing(s),
            'empty_notice': 'Oh, snap' in text(s),
            'tag_links': tag_links(s),
        }

    # 이상한 경로들
    odd = {}
    for name, url in [
        ('tags_root', '/blog/tags/'),
        ('unknown_tag', '/blog/tags/zzz-no-such-tag/'),
        ('uppercase_tag', '/blog/tags/Yeast/'),
        ('no_trailing_slash', '/blog/tags/yeast'),
        ('space_in_slug', '/blog/tags/a%20b/'),
    ]:
        c2 = client()  # 메시지(쿠키)가 서로 섞이지 않게 요청마다 새 클라이언트
        r = c2.get(url)
        entry = {'url': url, 'status': r.status_code, 'location': r.get('Location')}
        r2 = client().get(url, follow=True)
        s2 = soup(r2)
        entry['final_status'] = r2.status_code
        entry['redirect_chain'] = [list(x) for x in r2.redirect_chain]
        entry['final_posts'] = [p['title'] for p in listing(s2)]
        entry['final_messages'] = [text(m) for m in s2.select('ul.messages li')]
        odd[name] = entry

    # 태그 링크를 눌렀을 때: 목록·상세의 태그 href를 실제로 따라간 결과 (href별)
    # (상세 쪽 href는 아래에서 수집하므로 posts 캡처 뒤에 채운다)

    # --- 글 상세 ---
    posts = {}
    for p in index['posts']:
        r = c.get(p['href'])
        s = soup(r)
        body_col = s.select_one('.blog-meta').parent
        posts[p['href']] = {
            'status': r.status_code,
            'title_tag': text(s.find('title')),
            'h1': [text(h) for h in s.select('h1')],
            'intro': text(s.select_one('p.intro')),
            'authors': [text(a) for a in s.select('.blog-avatars .author')],
            'date': text(s.select_one('.blog-byline')),
            'tags': [{'text': text(a), 'href': a.get('href')} for a in s.select('a.btn-sm')],
            'headings': [text(h) for h in body_col.select('h2,h3,h4')],
            'body_text': text(body_col),
            'breadcrumb': [text(x) for x in s.select('.breadcrumb li')],
        }

    # 태그 링크를 따라가기: 목록과 상세에 나온 모든 href
    hrefs = sorted({l['href'] for l in index['tag_links']} | {t['href'] for p in posts.values() for t in p['tags']})
    clicks = {}
    for h in hrefs:
        r = client().get(h, follow=True)
        s = soup(r)
        clicks[h] = {
            'status': r.status_code,
            'redirect_chain': [list(x) for x in r.redirect_chain],
            'posts': [p['title'] for p in listing(s)],
            'viewing': text(s.select_one('.outline').parent) if s.select_one('.outline') else None,
        }

    save_golden('blog_tags.json', {'env': env, 'tags': tags, 'odd_paths': odd, 'click_results': clicks})
    save_golden('blog_posts.json', {'env': env, 'posts': posts})
    print('index posts:', [p['title'] for p in index['posts']])
    print('tags:', {k: [p['title'] for p in v['posts']] for k, v in tags.items()})
    print('odd:', odd)
    print('clicks:', clicks)


if __name__ == '__main__':
    main()
