"""문의 화면 HTML에서 사용자가 보는 것만 뽑는 함수. 캡처 스크립트와 test_contact.py 가 같이 쓴다.

마크업(클래스 이름 등)이 아니라 <form>, label, input/select/textarea, <main> 같은 의미 요소만 본다.
"""
from tests.helpers import soup, text

NOT_FIELDS = {'submit', 'hidden', 'button'}


def contact_form(s):
    """POST 하는 <form> 중 입력란이 있는 것(검색창 제외)을 고른다."""
    for form in s.find_all('form'):
        if form.get('method', '').lower() == 'post' and form.find(['input', 'select', 'textarea'], attrs={'name': 'subject'}):
            return form
    return None


def _field_elements(form):
    for el in form.find_all(['input', 'select', 'textarea']):
        if el.name == 'input' and el.get('type', 'text') in NOT_FIELDS:
            continue
        yield el


def field_value(el):
    """화면에 채워져 있는 값. select 는 선택된 option 값(없으면 브라우저가 보여 주는 첫 option)."""
    if el.name == 'select':
        chosen = el.find('option', selected=True) or el.find('option')
        return chosen.get('value') if chosen else None
    if el.name == 'textarea':
        return el.get_text().strip('\r\n')
    return el.get('value', '')


def field_summary(form):
    """필드 목록: 라벨, 필수 표시(*), 종류, 이름, 선택지, 안내 문구, 채워진 값, 최대 길이."""
    out = []
    for el in _field_elements(form):
        label = form.find('label', attrs={'for': el.get('id')})
        wrapper = label.parent if label is not None else None
        kind = el.name if el.name != 'input' else el.get('type', 'text')
        help_texts = [text(p) for p in wrapper.find_all('p')] if wrapper is not None else []
        out.append({
            'name': el.get('name'),
            'label': text(label),
            'marked_required': '*' in text(wrapper) if wrapper is not None else None,
            'kind': kind,
            'options': [[o.get('value'), text(o)] for o in el.find_all('option')] if el.name == 'select' else None,
            'help': help_texts,
            'value': field_value(el),
            'maxlength': el.get('maxlength'),
        })
    return out


def form_values(form):
    return {f['name']: f['value'] for f in field_summary(form)}


def alert_texts(s):
    """화면에 보이는 오류 문구."""
    return [text(el) for el in s.select('[role=alert]')]


def intro_paragraphs(s):
    """<main> 안에서 폼 밖에 있는 문단들(안내 문구)."""
    main = s.find('main')
    form = contact_form(s)
    return [text(p) for p in main.find_all('p') if form is None or form not in p.parents]


def page_main_text(s):
    return text(s.find('main'))


def has_form(s):
    return contact_form(s) is not None
