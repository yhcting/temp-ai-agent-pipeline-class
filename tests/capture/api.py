"""외부 연동 API(/api/v2/) 골든 캡처. 실행: python -m tests.capture.api  (저장소 루트, legacy 환경, 1단계에서 1회)

요청 목록(어떤 URL을 부르는가)은 여기에만 있고, 기대값(응답)은 현재 사이트(Wagtail 2.16)가 실제로 낸 값이다.
테스트(tests/test_api.py)는 골든에 기록된 method·url을 그대로 다시 호출해 응답을 비교한다.

만드는 파일 (tests/golden/):
  api_pages_list.json     /api/v2/pages/ 목록: 기본값, 페이지네이션, type 필터, fields, order
  api_pages_filters.json  /api/v2/pages/ 목록: search, 슬러그·id·child_of 등 필터
  api_pages_detail.json   /api/v2/pages/<id>/ 모든 페이지(30개)와 없는 id
  api_images.json         /api/v2/images/ 목록과 모든 이미지(37개) 상세
  api_documents.json      /api/v2/documents/ (문서 0개)
  api_errors.json         잘못된 쿼리 파라미터 등 오류 응답
  api_methods.json        GET 외 메서드, 슬래시 없는 주소(301), find 엔드포인트(302)
  api_info.json           (단언하지 않는 참고 자료) raw 본문의 키 순서, 응답 헤더

정규화 없음: 응답 JSON을 파싱한 그대로 저장한다.
"""
import json

from tests.capture._env import client, env_info
from tests.helpers import save_golden

PAGE_TYPES = [
    'base.HomePage', 'base.StandardPage', 'base.GalleryPage', 'base.FormPage',
    'blog.BlogIndexPage', 'blog.BlogPage',
    'breads.BreadsIndexPage', 'breads.BreadPage',
    'locations.LocationsIndexPage', 'locations.LocationPage',
]
P = '/api/v2/pages/'
I = '/api/v2/images/'
D = '/api/v2/documents/'

# 그룹 -> [(method, url)]. 아래에서 동적으로 늘리는 것(상세)은 뒤에서 채운다.
GROUPS = {}

GROUPS['api_pages_list.json'] = [('GET', P + q) for q in [
    '',
    # 페이지네이션 (기본 limit 20, 최대 20, 전체 30)
    '?limit=1', '?limit=5', '?limit=20', '?limit=5&offset=5', '?limit=5&offset=28', '?limit=20&offset=20',
    '?offset=10', '?offset=29', '?offset=30', '?offset=100', '?limit=0', '?limit=20&offset=29',
    '?limit=7&offset=0', '?limit=7&offset=7', '?limit=7&offset=14', '?limit=7&offset=21', '?limit=7&offset=28',
    # type 필터
    *[f'?type={t}' for t in PAGE_TYPES],
    '?type=wagtailcore.Page', '?type=blog.BlogPage&limit=2&offset=2',
    '?type=base.FormPage,blog.BlogPage', '?type=base.FormPage,blog.BlogPage&limit=3',
    # fields (이 사이트는 api_fields 를 정의하지 않아 기본 필드만 추가된다)
    '?fields=*&limit=20', '?fields=*&limit=20&offset=20', '?fields=%2A&limit=1',
    *[f'?fields=*&type={t}' for t in PAGE_TYPES],
    '?fields=seo_title,search_description&limit=3', '?fields=show_in_menus&type=breads.BreadPage&limit=3',
    '?fields=slug&type=blog.BlogPage', '?fields=html_url&limit=1', '?fields=alias_of&limit=1',
    '?fields=title,slug&limit=2', '?fields=-title&limit=2', '?fields=*,-title&limit=2', '?fields=_,title&limit=2',
    # order (first_published_at 은 3개 페이지가 같은 값이라 앞 2개만 본다: 동순위 순서에 기대지 않는다)
    '?order=title', '?order=-title', '?order=id', '?order=-id', '?order=slug', '?order=-slug',
    '?order=first_published_at&limit=2', '?order=-first_published_at&limit=2',
    '?order=title&type=breads.BreadPage', '?order=-id&limit=5&offset=5', '?order=title&limit=3&fields=*',
]]

GROUPS['api_pages_filters.json'] = [('GET', P + q) for q in [
    # 검색 (order 없는 검색은 검색엔진의 relevance 순서 그대로 고정한다)
    '?search=bread', '?search=cake', '?search=icelandic', '?search=yeast', '?search=zzzznothing',
    '?search=bread&order=title', '?search=bread&order=-title', '?search=cake&order=id',
    '?search=bread&type=breads.BreadPage', '?search=bread&type=blog.BlogPage', '?search=bread&limit=2&offset=2',
    '?search=bread%20cake', '?search=bread%20cake&search_operator=or', '?search=bread%20cake&search_operator=and',
    '?search=bread&fields=*&limit=2', '?search=',
    '?type=blog.BlogPage&search=yeast',
    # 필터
    '?slug=about', '?slug=wild-yeast', '?slug=nothing', '?id=60', '?id=62', '?title=About',
    '?show_in_menus=true', '?show_in_menus=false', '?show_in_menus=1', '?show_in_menus=true&fields=*',
    '?child_of=60', '?child_of=61', '?child_of=3', '?child_of=63', '?child_of=70',
    '?child_of=61&type=blog.BlogPage&order=title&fields=*&limit=2',
    '?child_of=3&order=-title&limit=3',
    '?descendant_of=60', '?descendant_of=61', '?descendant_of=3&type=breads.BreadPage&limit=3',
    '?ancestor_of=64', '?ancestor_of=62', '?ancestor_of=60',
    '?locale=en', '?locale=en&limit=3', '?translation_of=60',
    '?limit=1&limit=2',
]]

# 상세 (id 목록은 실행 시 목록 API에서 얻는다)
GROUPS['api_pages_detail.json'] = [('GET', P + q) for q in [
    '1/', '2/', '0/', '9999/', '-1/', 'abc/', '62/?foo=bar',
    '62/?fields=title', '62/?fields=*', '60/?fields=*', '62/?fields=nofield', '62/?format=json',
]]
GROUPS['api_images.json'] = [('GET', I + q) for q in [
    '', '?limit=1', '?limit=5&offset=5', '?limit=20', '?limit=20&offset=20', '?limit=20&offset=37', '?offset=35',
    '?fields=*&limit=20', '?fields=*&limit=20&offset=20', '?fields=width,height&limit=3', '?fields=tags&limit=2',
    '?fields=width&order=-id&limit=3', '?order=title', '?order=-title', '?order=id', '?order=-id&limit=5',
    '?search=bread', '?search=bread&order=title', '?search=zzzznothing', '?tags=bread', '?tags=x',
    '1/', '9999/', '8/?fields=*', '8/?fields=width', '8/?foo=bar', '8/?fields=nofield',
]]
GROUPS['api_documents.json'] = [('GET', D + q) for q in [
    '', '?limit=1', '?limit=5&offset=5', '?fields=*', '?fields=title', '?search=x', '?order=title', '?order=-id', '?tags=x',
    '1/', '9999/',
]]
GROUPS['api_errors.json'] = [('GET', p + q) for p, qs in [
    (P, ['?foo=bar', '?limit=abc', '?limit=-1', '?limit=21', '?limit=100', '?offset=abc', '?offset=-1',
         '?type=nope.Nope', '?type=nope', '?type=blog.BlogPage,nope.Nope', '?fields=nofield', '?fields=parent',
         '?fields=body&type=blog.BlogPage', '?order=foo', '?order=path', '?order=title,id', '?order=relevance&search=bread',
         '?child_of=9999', '?child_of=abc', '?child_of=1', '?child_of=2', '?descendant_of=1', '?descendant_of=9999',
         '?ancestor_of=1', '?ancestor_of=9999', '?translation_of=9999', '?locale=fr', '?show_in_menus=foo',
         '?tags=bread', '?type=blog.BlogPage&tags=x', '?html_url=x', '?search_operator=or', '?search=bread&order=relevance']),
    (I, ['?foo=1', '?type=x', '?limit=abc', '?limit=100', '?offset=-1', '?fields=nofield', '?order=created_at',
         '?order=foo', '?collection_id=1']),
    (D, ['?foo=1', '?limit=abc', '?limit=100', '?fields=nofield', '?order=foo']),
] for q in qs]
GROUPS['api_methods.json'] = (
    [(m, u) for u in (P, I, D, P + '62/') for m in ('POST', 'PUT', 'DELETE')]
    + [('HEAD', P), ('HEAD', I), ('HEAD', D), ('HEAD', P + '62/')]
    + [('GET', '/api/v2/pages'), ('GET', '/api/v2/images'), ('GET', '/api/v2/documents'),
       ('GET', '/api/v2/'), ('GET', '/api/v2/pages/find/?html_path=/blog/'),
       ('GET', '/api/v2/pages/find/?html_path=/blog/wild-yeast/'), ('GET', '/api/v2/pages/find/?html_path=/'),
       ('GET', '/api/v2/pages/find/?html_path=/nope/'), ('GET', '/api/v2/pages/find/'),
       ('GET', '/api/v2/images/find/?x=1'), ('GET', '/api/v2/documents/find/?x=1')]
)

def record(c, method, url):
    resp = getattr(c, method.lower())(url)
    case = {'method': method, 'url': url, 'status': resp.status_code}
    ctype = resp['Content-Type'] if resp.has_header('Content-Type') else None
    if resp.has_header('Location'):
        case['location'] = resp['Location']
    if method == 'HEAD':
        case['content_type'] = ctype
        case['body_empty'] = resp.content == b''
    elif ctype and ctype.startswith('application/json'):
        case['content_type'] = ctype
        case['body'] = json.loads(resp.content.decode('utf-8'))
    else:
        case['body_checked'] = False  # HTML(디버그 404 페이지)·리다이렉트: 상태 코드(와 Location)만 고정
    return case, resp


def main():
    c = client()
    # 모든 페이지·이미지의 id (목록 API에서 얻는다: 20개씩 이어 붙임)
    page_ids = []
    for off in (0, 20):
        page_ids += [i['id'] for i in c.get(f'{P}?limit=20&offset={off}').json()['items']]
    image_ids = []
    for off in (0, 20):
        image_ids += [i['id'] for i in c.get(f'{I}?limit=20&offset={off}').json()['items']]
    assert len(page_ids) == 30 and len(image_ids) == 37, (len(page_ids), len(image_ids))
    GROUPS['api_pages_detail.json'] += [('GET', f'{P}{i}/') for i in sorted(page_ids)]
    GROUPS['api_images.json'] += [('GET', f'{I}{i}/') for i in sorted(image_ids)]

    info = {'_env': env_info(), 'raw_key_order': {}, 'response_headers': {}}
    total = 0
    for fname, requests in GROUPS.items():
        cases = {}
        for method, url in requests:
            case, resp = record(c, method, url)
            name = f'{method} {url}'
            assert name not in cases, name
            assert case['status'] < 500, (name, case['status'])  # 500은 고정하지 않는다(보고 대상)
            cases[name] = case
            if method == 'GET' and resp.status_code == 200 and 'body' in case:
                if url in (P, I, D, P + '62/', I + '8/', P + '?fields=*&limit=20', I + '?fields=*&limit=20'):
                    info['raw_key_order'][url] = body_keys(resp)
                    info['response_headers'][url] = {k: v for k, v in resp.items()}
        save_golden(fname, {'_env': env_info(), 'cases': cases})
        total += len(cases)
        print(f'{fname}: {len(cases)} cases')
    save_golden('api_info.json', info)
    print('total', total)


def body_keys(resp):
    """raw 본문에서 최상위·첫 항목·meta의 키가 나온 순서."""
    ordered = json.loads(resp.content.decode('utf-8'), object_pairs_hook=lambda pairs: [(k, v) for k, v in pairs])

    def keys(pairs):
        return [k for k, _ in pairs]

    out = {'top': keys(ordered)}
    d = dict(ordered)
    if 'items' in d and d['items']:
        first = d['items'][0]
        out['first_item'] = keys(first)
        out['first_item_meta'] = keys(dict(first)['meta'])
        out['meta'] = keys(d['meta'])
    elif 'meta' in d:
        out['meta'] = keys(d['meta'])
    return out


if __name__ == '__main__':
    main()
