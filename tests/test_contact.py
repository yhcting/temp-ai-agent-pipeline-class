"""문의(/contact-us/) 기능 고정 테스트. request.md "유지할 기능" 중 "문의: 문의를 보내면 감사 화면이 뜬다".

기대값은 tests/golden/contact_*.json (현재 사이트에 실제로 GET/POST 해서 캡처). 캡처: python -m tests.capture.contact
제출은 골든 DB 복사본에서 일어나고 테스트가 끝나면 롤백된다(브라우저 테스트만 서버 쪽이라 직접 지운다).
"""
import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from tests.capture import contact_extract as ce
from tests.helpers import load_golden, soup

URL = '/contact-us/'


def _submissions():
    from wagtail.contrib.forms.models import FormSubmission
    return FormSubmission.objects


def _form_data(submission):
    import json
    data = submission.form_data
    return json.loads(data) if isinstance(data, str) else dict(data)


@pytest.fixture(scope='module')
def g_form():
    return load_golden('contact_form.json')


@pytest.fixture(scope='module')
def g_submit():
    return load_golden('contact_submit.json')


def test_get_shows_contact_page_with_title_and_intro(client, g_form):
    """문의 페이지가 200으로 열리고 제목과 안내 문구가 보인다. (문의)"""
    response = client.get(URL)
    assert response.status_code == g_form['status'] == 200
    s = soup(response)
    assert s.find('h1').get_text(strip=True) == g_form['title']
    assert ce.intro_paragraphs(s) == g_form['intro_paragraphs']


def test_get_form_fields_labels_required_kind_choices(client, g_form):
    """폼의 필드 구성(라벨·필수 표시·종류·선택지·안내문·미리 채운 값)이 그대로다. (문의)"""
    s = soup(client.get(URL))
    form = ce.contact_form(s)
    assert form is not None, '문의 폼을 찾지 못했다'
    assert ce.field_summary(form) == g_form['fields']


def test_get_form_posts_back_to_same_page_with_submit_button(client, g_form):
    """폼이 같은 주소로 POST 하고 제출 단추가 있다. (문의)"""
    form = ce.contact_form(soup(client.get(URL)))
    assert form.get('action') == g_form['form_action']
    assert form.get('method').upper() == g_form['form_method'].upper()
    assert len(form.select('input[type=submit], button[type=submit]')) == g_form['submit_buttons'] >= 1


def test_valid_post_shows_thank_you_screen(client, g_submit):
    """유효한 문의를 보내면 감사 화면이 뜨고 입력 폼은 더 보이지 않는다. (문의: 감사 화면)"""
    response = client.post(URL, g_submit['valid_payload'], follow=True)
    assert response.status_code == g_submit['follow_status'] == 200
    s = soup(response)
    assert ce.page_main_text(s) == g_submit['landing_main_text']
    assert not ce.has_form(s)


def test_valid_post_saves_exactly_one_submission(client, g_submit):
    """유효한 제출은 제출 기록(FormSubmission)을 정확히 1건 늘리고 입력한 값을 그대로 저장한다. (문의: 제출 기록)"""
    before_count = _submissions().count()
    before = timezone.now()
    client.post(URL, g_submit['valid_payload'])
    after = timezone.now()
    assert _submissions().count() - before_count == g_submit['submissions_added'] == 1
    saved = _submissions().order_by('-id')[0]
    assert _form_data(saved) == g_submit['saved_form_data'] == g_submit['valid_payload']
    assert saved.page.url_path == g_submit['saved_page']
    assert before <= saved.submit_time <= after


def test_valid_post_ignores_unknown_fields(client, g_submit):
    """폼에 없는 입력은 저장되지 않는다(저장 값은 폼 필드 5개뿐). (문의: 제출 기록)"""
    client.post(URL, dict(g_submit['valid_payload'], injected='zzz'))
    saved = _submissions().order_by('-id')[0]
    assert _form_data(saved) == g_submit['saved_form_data']


def test_valid_post_sends_notification_email(client, g_submit):
    """유효한 제출은 알림 메일 1통을 보낸다: 제목·보내는이·받는이·본문(라벨: 값). (문의: 이메일)"""
    mail.outbox.clear()
    client.post(URL, g_submit['valid_payload'])
    expected = g_submit['mail']
    assert len(mail.outbox) == 1 == expected['count']
    msg = mail.outbox[0]
    assert msg.subject == expected['subject']
    assert msg.from_email == expected['from']
    assert list(msg.to) == expected['to']
    assert list(msg.cc) == expected['cc'] and list(msg.bcc) == expected['bcc']
    assert msg.body == expected['body']
    assert msg.content_subtype == expected['content_subtype']
    assert len(getattr(msg, 'alternatives', [])) == expected['alternatives']


def test_existing_seed_submission_is_still_there():
    """시드에 들어 있는 기존 제출 1건(시험 제출이 아닌 원래 데이터)이 그대로 있다. (문의: 제출 기록)"""
    seed = load_golden('data_site.json')['form_submissions']
    assert len(seed) >= 1
    stored = [_form_data(s) for s in _submissions().order_by('id')]
    assert stored[:len(seed)] == [x['form_data'] for x in seed]


INVALID_NAMES = [c['name'] for c in load_golden('contact_invalid.json')['cases']]


@pytest.mark.parametrize('name', INVALID_NAMES)
def test_invalid_post_is_rejected_without_saving(client, name):
    """필수 누락·형식 오류 제출은 감사 화면이 아니라 폼을 다시 보여 주고, 기록도 메일도 만들지 않으며, 입력값을 남긴다. (문의)"""
    case = next(c for c in load_golden('contact_invalid.json')['cases'] if c['name'] == name)
    before = _submissions().count()
    mail.outbox.clear()
    response = client.post(URL, case['payload'])
    assert response.status_code == case['status'] == 200
    assert response.get('Location') is None
    s = soup(response)
    assert _submissions().count() - before == case['submissions_added'] == 0
    assert len(mail.outbox) == case['mails_sent'] == 0
    assert ce.has_form(s) is case['has_form'] is True
    assert ('Thanks!' in ce.page_main_text(s)) is case['main_text_has_thanks'] is False
    assert ce.alert_texts(s) == case['alerts']
    assert ce.form_values(ce.contact_form(s)) == case['values_after']


def test_invalid_post_shows_error_message_for_subject_only(client):
    """현재 화면은 제목 칸의 오류 문구만 보여 준다(다른 칸은 오류 문구 없음)를 그대로 고정한다. (문의)"""
    cases = {c['name']: c for c in load_golden('contact_invalid.json')['cases']}
    assert cases['missing_subject']['alerts'] == ['This field is required.']
    assert cases['subject_too_long']['alerts'] == ['Ensure this value has at most 255 characters (it has 256).']
    for name in ('missing_your_name', 'missing_your_email', 'missing_body', 'invalid_email', 'invalid_purpose'):
        assert cases[name]['alerts'] == [], name


def test_post_with_csrf_enforced_requires_token_then_succeeds(g_submit):
    """CSRF 검사를 켜면 토큰 없는 POST는 403, GET으로 받은 토큰을 실어 보내면 감사 화면이 뜬다. (문의)"""
    golden = load_golden('contact_csrf.json')
    strict = Client(HTTP_HOST='127.0.0.1:8000', enforce_csrf_checks=True)
    before = _submissions().count()
    assert strict.post(URL, g_submit['valid_payload']).status_code == golden['status_without_token'] == 403
    assert _submissions().count() == before
    page = strict.get(URL)
    token = soup(page).find('input', attrs={'name': 'csrfmiddlewaretoken'})['value']
    response = strict.post(URL, dict(g_submit['valid_payload'], csrfmiddlewaretoken=token), follow=True)
    assert response.status_code == golden['status_with_token'] == 200
    assert ce.page_main_text(soup(response)) == golden['landing_main_text']
    assert _submissions().count() - before == golden['submissions_added_total'] == 1


@pytest.mark.browser
def test_browser_fills_and_submits_contact_form(bakery_server, page, g_submit, django_db_blocker):
    """실제 브라우저에서 폼을 채워 제출하면 감사 문구가 보이고 서버가 제출을 저장한다. (문의: 감사 화면)

    bakery_server 는 DB 롤백이 없다. 이 테스트가 만든 제출은 끝에서 직접 지워 다른 테스트의 제출 수에 영향이 없게 한다.
    """
    payload = g_submit['browser_payload']
    with django_db_blocker.unblock():
        existing_ids = set(_submissions().values_list('id', flat=True))
    try:
        page.goto(bakery_server + URL)
        for name in ('subject', 'your_name', 'your_email', 'body'):
            page.fill(f'[name="{name}"]', payload[name])
        page.select_option('[name="purpose"]', payload['purpose'])
        with page.expect_navigation():
            page.click('input[type=submit], button[type=submit]')
        thanks = ' '.join(page.inner_text('main').split())
        assert thanks == g_submit['landing_main_text']
        assert page.locator('[name="subject"]').count() == 0
        with django_db_blocker.unblock():
            new = [s for s in _submissions().exclude(id__in=existing_ids)]
            assert len(new) == 1
            assert _form_data(new[0]) == payload
    finally:
        with django_db_blocker.unblock():
            _submissions().exclude(id__in=existing_ids).delete()
