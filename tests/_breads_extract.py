"""빵 테스트와 캡처 스크립트가 함께 쓰는 추출 함수: HTML에서 보이는 글자·링크·그림 정보만 뽑는다."""
import io

from PIL import Image as PILImage

from tests.helpers import soup, text


def _img_info(img):
    return {
        'alt': img.get('alt'),
        'width': int(img['width']),
        'height': int(img['height']),
        'src': img['src'],
    }


def extract_list(s):
    """목록 페이지: 빵 항목(제목·링크·원산지·종류·그림)을 화면 순서대로."""
    items = []
    for a in s.find('main').find_all('a', href=True):
        h2 = a.find('h2')
        if h2 is None:
            continue
        meta = {}
        for li in a.find_all('li'):
            label = text(li.find('span'))
            meta[label] = text(li)[len(label):].strip()
        items.append({
            'title': text(h2),
            'href': a['href'],
            'labels': list(meta),
            'origin': meta.get('Origin'),
            'type': meta.get('Type'),
            'img': _img_info(a.find('img')),
        })
    return items


def extract_detail(s):
    """상세 페이지: 제목·소개·원산지·종류·재료·그림."""
    main = s.find('main')
    meta = {}
    for h4 in main.find_all('h4'):
        label = text(h4)
        if label == 'Ingredients':
            meta[label] = [text(li) for li in h4.find_next_sibling('ul').find_all('li')]
        else:
            meta[label] = text(h4.find_next_sibling('p'))
    intro = main.find(class_='introduction')
    return {
        'document_title': text(s.find('title')),
        'h1': text(main.find('h1')),
        'introduction': text(intro),
        'labels': list(meta),
        'origin': meta.get('Origin'),
        'type': meta.get('Type'),
        'ingredients': meta.get('Ingredients', []),
        'imgs': [_img_info(i) for i in main.find_all('img')],
        'breadcrumb': extract_breadcrumb(s),
    }


def extract_breadcrumb(s):
    ol = s.find('ol', class_='breadcrumb')
    if ol is None:
        return None
    return [[text(li), (li.find('a') or {}).get('href')] for li in ol.find_all('li')]


def extract_pagination(s):
    nav = s.find('nav', attrs={'aria-label': 'Pagination'})
    return text(nav) if nav is not None else None


def titles_of(response):
    return [i['title'] for i in extract_list(soup(response))]


def fetch_image(client, img):
    """그림 URL을 실제로 요청해 (상태코드, 종류, 크기)를 돌려준다."""
    response = client.get(img['src'])
    body = b''.join(response.streaming_content) if response.streaming else response.content
    size = None
    if response.status_code == 200:
        size = list(PILImage.open(io.BytesIO(body)).size)
    return response.status_code, response['Content-Type'], size


def check_image_served(client, img):
    status, ctype, size = fetch_image(client, img)
    assert status == 200, f"그림 {img['src']} 이(가) {status}"
    assert ctype.startswith('image/'), f"그림 {img['src']} 의 Content-Type 이 {ctype}"
    assert size == [img['width'], img['height']], f"그림 {img['src']} 의 실제 크기 {size} != 태그의 {img['width']}x{img['height']}"


def strip_src(img):
    return {k: v for k, v in img.items() if k != 'src'}
