"""검색 골든 캡처. 실행: python -m tests.capture.search  (저장소 루트, legacy 환경, 1단계에서 1회)

저장: tests/golden/search_queries.json
현재 사이트(Wagtail 2.16, DB 검색 백엔드)를 실제로 요청해 보이는 것(제목·링크·안내 문구)만 뽑는다.
검색 요청 파라미터 이름은 `q` (헤더 검색창의 input name). `query` 는 현재 무시된다(특이사항으로 같이 캡처).
"""
from tests.capture._env import client, env_info

from tests.helpers import save_golden, soup, text

# 그룹: 어떤 기능을 지키려는 쿼리인지. 값은 URL 쿼리 문자열(딕셔너리).
QUERIES = {
    'by_type': [  # 한 종류만 잡는 단어
        {'q': 'yeast'},        # 글
        {'q': 'bagel'},        # 빵
        {'q': 'Reykjavik'},    # 매장
        {'q': 'sourdough'},    # 글(본문에만 있는 단어)
        {'q': 'butter'},       # 글(본문)
    ],
    'mixed': [  # 여러 종류가 섞이는 단어
        {'q': 'bread'},        # 빵 + 글
        {'q': 'soda'},         # 빵 + 글
        {'q': 'baking'},       # 빵 + 글
        {'q': 'iceland'},      # 매장 + 글
        {'q': 'cream'},        # 매장 + 글
        {'q': 'pie'},          # 매장 + 글
        {'q': 'cake'},         # 매장 + 글
        {'q': 'bread soda'},   # 여러 단어
    ],
    'case': [  # 대소문자
        {'q': 'BREAD'}, {'q': 'Bread'}, {'q': 'ICELAND'}, {'q': 'yEaSt'},
    ],
    'no_result': [  # 결과 없는 단어
        {'q': 'zzzzz'}, {'q': 'Wagtail'}, {'q': 'Mexico'}, {'q': 'london'},
    ],
    'empty': [  # 빈 쿼리·파라미터 이름 다름
        {'q': ''}, {}, {'query': 'bread'},
    ],
    'engine_sensitive': [  # 검색 엔진 구현에 따라 달라질 수 있는 입력(따로 묶어 둔다)
        {'q': 'hofn'}, {'q': 'Höfn'}, {'q': '"bread"'}, {'q': 'bread*'}, {'q': '!!!'}, {'q': "'"},
    ],
}


def result_items(s):
    items = []
    for li in s.select('.col-md-8 ul > li'):
        h4 = li.find('h4')
        a = h4.find('a')
        items.append({
            'label': text(h4).replace(text(a), '').strip(),
            'title': text(a),
            'href': a.get('href'),
            'li_text': text(li),
        })
    return items


def snapshot(r):
    s = soup(r)
    col = s.select_one('.col-md-8')
    return {
        'status': r.status_code,
        'title': text(s.find('title')),
        'h1': [text(h) for h in s.select('h1')],
        'col_text': text(col),
        'results': result_items(s),
        'paginated': bool(s.select('.pagination')),
    }


def main():
    env = env_info()
    out = {'env': env, 'queries': [], 'page_param': [], 'form_click': None}
    for group, qs in QUERIES.items():
        for params in qs:
            r = client().get('/search/', params)
            entry = snapshot(r)
            entry.update({'group': group, 'params': params})
            out['queries'].append(entry)

    # 쪽 번호: 결과가 10개 미만이라 쪽이 하나뿐이다. 이상한 page 값도 같은 결과가 나온다.
    for page in ['1', '2', '999', '0', '-1', 'abc']:
        r = client().get('/search/', {'q': 'iceland', 'page': page})
        entry = snapshot(r)
        entry['page'] = page
        out['page_param'].append(entry)

    # 헤더 검색창을 실제로 쓰는 경로: 홈의 폼에서 action 과 입력 이름을 읽어 제출
    r = client().get('/')
    form = soup(r).select_one('form.search')
    out['form'] = {'action': form.get('action'), 'method': form.get('method'),
                   'input_name': form.find('input').get('name')}
    r = client().get(form.get('action'), {form.find('input').get('name'): 'bagel'}, follow=True)
    entry = snapshot(r)
    entry['redirect_chain'] = [list(x) for x in r.redirect_chain]
    out['form_click'] = entry

    # 고정하지 않고 기록만: 공백뿐인 쿼리 q='  ' 는 현재 서버 오류(500)다(wagtail DB 검색이 빈 쿼리 객체를 컴파일하다 AttributeError).
    out['not_pinned'] = {'q_whitespace_only': '현재 500(AttributeError). 버그처럼 보여 고정하지 않았다. 승급 뒤 결과는 사용자 결정.'}
    save_golden('search_queries.json', out)
    for e in out['queries']:
        print(e['group'], e['params'], e['status'], [(x['label'], x['title']) for x in e['results']], e['col_text'][:50] if not e['results'] else '')
    print(out['form'], out['form_click']['redirect_chain'], [x['title'] for x in out['form_click']['results']])
    print([(e['page'], [x['title'] for x in e['results']]) for e in out['page_param']])


if __name__ == '__main__':
    main()
