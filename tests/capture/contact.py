"""contact 영역 골든 캡처. 실행: python -m tests.capture.contact  (저장소 루트, legacy 환경)

현재 사이트(Wagtail 2.16)의 /contact-us/ 에 실제로 GET/POST 해서 얻은 결과를 tests/golden/contact_*.json 에 저장한다.
제출은 골든 DB의 임시 복사본에서 일어나며 골든 원본은 변하지 않는다.
"""
import json

from django.core import mail
from django.test import Client
from django.test.utils import setup_test_environment

from tests.capture._env import client, env_info
from tests.capture import contact_extract as ce
from tests.helpers import save_golden, soup

setup_test_environment()  # 메일 백엔드를 locmem 으로 (pytest-django 와 같은 조건)
from wagtail.contrib.forms.models import FormSubmission  # noqa: E402

env = env_info()
URL = '/contact-us/'

VALID = {
    'subject': '빵 주문 문의 (Order)',
    'your_name': '김하늘',
    'your_email': 'haneul@example.com',
    'purpose': 'Question',
    'body': '첫 줄입니다.\n둘째 줄: 바게트 3개 & 식빵 <2>개',
}
BROWSER = {
    'subject': 'Browser e2e',
    'your_name': 'Playwright Tester',
    'your_email': 'e2e@example.com',
    'purpose': 'Feedback',
    'body': 'Filled in a real browser.',
}

c = client()

# 1) GET: 폼 구성
r = c.get(URL)
s = soup(r)
form = ce.contact_form(s)
save_golden('contact_form.json', {
    'env': env, 'url': URL, 'status': r.status_code,
    'title': s.find('h1').get_text(strip=True),
    'intro_paragraphs': ce.intro_paragraphs(s),
    'form_action': form.get('action'), 'form_method': form.get('method'),
    'submit_buttons': len(form.select('input[type=submit], button[type=submit]')),
    'fields': ce.field_summary(form),
})

# 2) 유효한 POST (직접 응답 확인 + 리다이렉트를 따라가는 제출은 따로)
subs_before = FormSubmission.objects.count()
mail.outbox.clear()
r = c.post(URL, VALID)
s = soup(r)
added = FormSubmission.objects.count() - subs_before
saved = FormSubmission.objects.order_by('-id')[0]
msg = mail.outbox[0]
mails_sent = len(mail.outbox)
r_follow = Client(HTTP_HOST='127.0.0.1:8000').post(URL, BROWSER, follow=True)
save_golden('contact_submit.json', {
    'env': env, 'valid_payload': VALID, 'browser_payload': BROWSER,
    'status': r.status_code, 'location': r.get('Location'),
    'landing_main_text': ce.page_main_text(s),
    'landing_has_form': ce.has_form(s),
    'submissions_added': added,
    'saved_page': saved.page.url_path,
    'saved_form_data': saved.form_data if isinstance(saved.form_data, dict) else json.loads(saved.form_data),
    'follow_chain': r_follow.redirect_chain, 'follow_status': r_follow.status_code,
    'mail': {
        'count': mails_sent,
        'subject': msg.subject, 'from': msg.from_email, 'to': list(msg.to), 'cc': list(msg.cc), 'bcc': list(msg.bcc),
        'body': msg.body, 'content_subtype': msg.content_subtype, 'alternatives': len(getattr(msg, 'alternatives', [])),
    },
})

# 3) 유효하지 않은 POST
base = dict(VALID)
cases = {}
for k in VALID:
    cases['missing_' + k] = {kk: v for kk, v in VALID.items() if kk != k}
cases['empty'] = {}
cases['invalid_email'] = dict(base, your_email='not-an-email')
cases['invalid_purpose'] = dict(base, purpose='Nope')
cases['subject_too_long'] = dict(base, subject='x' * 256)
cases['whitespace_body'] = dict(base, body='   ')
out = []
for name, payload in cases.items():
    sb, mb = FormSubmission.objects.count(), len(mail.outbox)
    r = c.post(URL, payload)
    s = soup(r)
    form = ce.contact_form(s)
    out.append({
        'name': name, 'payload': payload, 'status': r.status_code, 'location': r.get('Location'),
        'submissions_added': FormSubmission.objects.count() - sb, 'mails_sent': len(mail.outbox) - mb,
        'alerts': ce.alert_texts(s), 'has_form': form is not None,
        'values_after': ce.form_values(form) if form else None,
        'main_text_has_thanks': 'Thanks!' in ce.page_main_text(s),
    })
save_golden('contact_invalid.json', {'env': env, 'cases': out})

# 4) CSRF 검사를 켠 클라이언트
cc = Client(HTTP_HOST='127.0.0.1:8000', enforce_csrf_checks=True)
sb = FormSubmission.objects.count()
r_no = cc.post(URL, VALID)
r_get = cc.get(URL)
token = soup(r_get).find('input', attrs={'name': 'csrfmiddlewaretoken'})['value']
r_ok = cc.post(URL, dict(VALID, csrfmiddlewaretoken=token))
save_golden('contact_csrf.json', {
    'env': env, 'status_without_token': r_no.status_code,
    'status_with_token': r_ok.status_code,
    'landing_main_text': ce.page_main_text(soup(r_ok)),
    'submissions_added_total': FormSubmission.objects.count() - sb,
})
print('saved contact_*.json')
