"""테스트 도구가 제대로 도는지 확인하는 인프라 점검. 앱 기능 테스트는 영역별 파일에 있다."""
import json

import pytest

from tests.helpers import ROOT, soup


def test_db_is_golden_copy_with_expected_counts():
    """DB 복사본의 페이지·이미지 수가 golden/counts.json 과 같다."""
    try:
        from wagtail.models import Page  # Wagtail 3+
    except ImportError:
        from wagtail.core.models import Page  # Wagtail 2.x
    from wagtail.images.models import Image

    counts = json.loads((ROOT / 'golden' / 'counts.json').read_text(encoding='utf-8'))
    assert Page.objects.count() == counts['pages_total'] == 31
    assert Image.objects.count() == counts['images'] == 37


def test_home_renders_without_debug_toolbar(client):
    """홈이 200이고 debug toolbar가 HTML에 끼어들지 않는다."""
    response = client.get('/')
    assert response.status_code == 200
    assert 'djDebug' not in response.content.decode('utf-8')
    assert soup(response).find('title') is not None


@pytest.mark.browser
def test_browser_can_open_home_at_narrow_width(bakery_server, page):
    """Playwright로 bakery_server 홈을 375px 폭에서 연다."""
    page.set_viewport_size({'width': 375, 'height': 700})
    response = page.goto(bakery_server + '/')
    assert response.status == 200
    assert page.title()
