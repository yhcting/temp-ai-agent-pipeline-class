"""매장 테스트와 캡처 스크립트가 함께 쓰는 추출 함수: HTML에서 보이는 글자·링크·그림 정보만 뽑는다."""
import re

from tests.helpers import soup, text

OPEN_PHRASE = 'This location is currently open'
CLOSED_PHRASE = 'Sorry, this location is currently closed'
KEY_PLACEHOLDER = '<GOOGLE_MAP_API_KEY>'


def main_text(s):
    return text(s.find('main'))


def status_of(s):
    """상세 페이지의 영업 상태 문구: 'open' / 'closed' (둘 중 정확히 하나만 보여야 한다)."""
    body = main_text(s)
    found = [name for name, phrase in (('open', OPEN_PHRASE), ('closed', CLOSED_PHRASE)) if phrase in body]
    assert len(found) == 1, f'영업 상태 문구가 {found}'
    return found[0]


def hours_text(s):
    """'Opening hours' 와 'Address' 사이의 보이는 글자. 예: 'MON: 8 a.m. - 6 p.m. TUES: ... SAT: Closed'."""
    body = main_text(s)
    start = body.index('Opening hours') + len('Opening hours')
    end = body.index('Address', start)
    return re.sub(r'\s+:', ':', body[start:end]).strip()


def hours_datetime_attrs(s):
    return [t['datetime'] for t in s.find('main').find_all('time')]


def _img_size(img):
    return [int(img['width']), int(img['height'])]


def extract_detail(s, google_key):
    """상세 페이지에서 상태를 뺀 나머지 보이는 정보."""
    main = s.find('main')
    hero = main.find(style=re.compile('background-image'))
    hero_url = re.search(r"url\('([^']*)'\)", hero['style']).group(1)
    script = next(t.decode_contents() for t in main.find_all('script') if 'initMap' in t.decode_contents())
    lat, lng = re.search(r'center:\s*\{\s*lat:\s*(\S+?),\s*lng:\s*(\S+?)\s*\}', script).groups()
    map_src = main.find('script', src=re.compile('maps.googleapis.com'))['src']
    body = main.find(class_='location-body')
    fragments = [text(e) for e in body.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']) if text(e)]
    intro = main.find(class_='intro')
    return {
        'document_title': text(s.find('title')),
        'h1': text(main.find('h1')),
        'introduction': text(intro),
        'address_lines': list(main.find('address').stripped_strings),
        'hours_text': hours_text(s),
        'hours_datetime_attrs': hours_datetime_attrs(s),
        'body_fragments': fragments,
        'map_lat': lat,
        'map_lng': lng,
        'map_marker_title': re.search(r"title:\s*'(.*?)'", script).group(1),
        'map_script_src': map_src.replace(google_key, KEY_PLACEHOLDER),
        'hero_url': hero_url,
        'breadcrumb': extract_breadcrumb(s),
    }


def extract_breadcrumb(s):
    ol = s.find('ol', class_='breadcrumb')
    if ol is None:
        return None
    return [[text(li), (li.find('a') or {}).get('href')] for li in ol.find_all('li')]


def extract_index(s):
    items = []
    for item in s.find('main').find_all(class_='location-list-item'):
        links = item.find_all('a', href=True)
        img = item.find('img')
        items.append({
            'title': text(item.find(class_='title')),
            'href': links[0]['href'],
            'address': text(item.find('address')),
            'map_link': next(a['href'] for a in links if 'maps' in a['href']),
            'map_link_text': text(next(a for a in links if 'maps' in a['href'])),
            'img': {'alt': img.get('alt'), 'size': _img_size(img), 'src': img['src']},
        })
    return items


# ---- 영업 상태를 캡처할 시각 목록 (캡처 스크립트만 쓴다. 테스트는 골든에 적힌 시각을 그대로 쓴다) ----
# 기준 주: 2024-01-01(월) ~ 2024-01-07(일). 매장마다, 요일마다 00:00:00 · 12:00:00 · 23:59:59 와
# (영업하는 날이면) 여는 시각 1초 전/정각, 닫는 시각 정각/1초 후를 고른다.
_DAY_INDEX = {'MON': 0, 'TUES': 1, 'WED': 2, 'THUR': 3, 'FRI': 4, 'SAT': 5, 'SUN': 6}
_EXTRA = [
    ('자정 경계: 일 23:59:59 의 다음 초 = 월 00:00:00', '2024-01-08T00:00:00'),
    ('같은 월요일 정오, 다른 날짜', '2024-02-26T12:00:00'),
    ('같은 월요일 정오, 다른 해', '2025-06-02T12:00:00'),
    ('윤일(목) 10시', '2024-02-29T10:00:00'),
    ('해넘이 화 23:59:59', '2024-12-31T23:59:59'),
    ('해넘이 수 00:00:00', '2025-01-01T00:00:00'),
    ('미국 서머타임 시작일(일) 정오', '2024-03-10T12:00:00'),
    ('미국 서머타임 끝나는 날(일) 10시', '2024-11-03T10:00:00'),
    ('골든 DB 캡처 무렵(목) 정오', '2026-12-10T12:00:00'),
    ('평일(수) 이른 아침 6시 정각 직전', '2024-01-03T05:59:59'),
    ('평일(수) 6시 정각', '2024-01-03T06:00:00'),
]


def instants_for(db_hours):
    """db_hours: [[day, opening 'HH:MM:SS' 또는 None, closing 또는 None, closed], ...] -> [(설명, instant)]"""
    import datetime
    out = []
    for day, opening, closing, closed in db_hours:
        date = datetime.date(2024, 1, 1 + _DAY_INDEX[day])
        name = date.strftime('%a')
        picks = [('00:00:00', '자정'), ('12:00:00', '정오'), ('23:59:59', '하루 끝')]
        if opening and closing and not closed:
            o = datetime.datetime.combine(date, datetime.time.fromisoformat(opening))
            c = datetime.datetime.combine(date, datetime.time.fromisoformat(closing))
            one = datetime.timedelta(seconds=1)
            for t, label in ((o - one, '여는 시각 1초 전'), (o, '여는 시각'), (c, '닫는 시각'), (c + one, '닫는 시각 1초 후')):
                picks.append((t.strftime('%H:%M:%S'), label))
        for t, label in picks:
            out.append((f'{name} {label}', f'{date.isoformat()}T{t}'))
    out.extend(_EXTRA)
    return sorted(set(out), key=lambda x: x[1])
