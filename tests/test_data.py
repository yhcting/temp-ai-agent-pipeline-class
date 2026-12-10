"""데이터 고정 테스트. request.md "유지할 기능" 중 "데이터: DB의 페이지와 이미지가 그대로다".

기대값: golden/counts.json(0단계 수치) + tests/golden/data_*.json (현재 DB를 읽어 캡처. 캡처: python -m tests.capture.data).
읽기만 하는 테스트다. 앱 라벨·마이그레이션 이름처럼 승급에서 정당하게 바뀔 수 있는 것은 단언하지 않는다
(마이그레이션은 프로젝트 앱의 기존 이력이 남아 있는지만 본다).
"""
import json

import pytest

from tests.capture import data_dump as dump
from tests.helpers import ROOT, load_golden


def _counts_json():
    return json.loads((ROOT / 'golden' / 'counts.json').read_text(encoding='utf-8'))


PAGES = load_golden('data_pages.json')['pages']


def _by_model(counts):
    """타입별 수의 키 'wagtailcore.page'에서 앱 라벨을 떼고 모델 이름만 쓴다.

    앱 라벨이 승급에서 바뀌는 것은 정당한 차이로 인정했다(사용자 결정 D3, 2026-12-10).
    """
    out = dict(counts)
    out['pages_by_type'] = {key.split('.')[-1]: n for key, n in counts['pages_by_type'].items()}
    return out


def test_counts_match_baseline_numbers():
    """페이지 총수·공개 수·이미지·문서·태그 수와 타입별 페이지 수가 golden/counts.json 과 같다. (데이터)"""
    expected = _counts_json()
    actual, expected = _by_model(dump.counts()), _by_model(expected)
    for key in ('pages_total', 'pages_live', 'images', 'documents', 'tags', 'pages_by_type'):
        assert actual[key] == expected[key], key


def test_counts_match_captured_golden():
    """같은 수치가 tests/golden/data_counts.json 캡처와도 같다. (데이터)"""
    golden = load_golden('data_counts.json')
    golden.pop('env')
    assert _by_model(dump.counts()) == _by_model(golden)


def test_page_tree_matches_baseline_list():
    """페이지 트리(깊이|경로|제목, 트리 순서)가 golden/counts.json 의 page_tree 와 같다. (데이터)"""
    expected = _counts_json()['page_tree']
    actual = [f"{p['depth']}|{p['url_path']}|{p['title']}" for p in dump.tree()]
    assert actual == expected


def test_page_tree_matches_captured_golden():
    """페이지 트리의 내부 경로·slug·공개 여부·타입까지 캡처와 같다. (데이터)"""
    assert dump.tree() == load_golden('data_tree.json')['tree']


def test_every_page_is_live_and_types_are_the_expected_classes():
    """모든 페이지가 공개 상태이고 타입별 클래스 수(블로그 6·빵 11·매장 6 …)가 그대로다. (데이터)"""
    tree = dump.tree()
    assert all(p['live'] for p in tree)
    by_class = {}
    for p in tree:
        by_class[p['type']] = by_class.get(p['type'], 0) + 1
    golden_by_class = {}
    for p in load_golden('data_tree.json')['tree']:
        golden_by_class[p['type']] = golden_by_class.get(p['type'], 0) + 1
    assert by_class == golden_by_class
    assert by_class['BlogPage'] == 6 and by_class['BreadPage'] == 11 and by_class['LocationPage'] == 6  # counts.json 과 같은 값


def test_images_list_matches_golden():
    """이미지 37개의 제목·파일 경로·크기·너비·높이·태그·컬렉션이 그대로다. (데이터)"""
    golden = load_golden('data_images.json')['images']
    keys = ('id', 'title', 'file', 'file_size', 'width', 'height', 'tags', 'collection')
    assert [{k: i[k] for k in keys} for i in dump.images()] == [{k: i[k] for k in keys} for i in golden]


def test_image_files_exist_on_disk_with_same_size():
    """모든 이미지 원본 파일이 media 에 있고 디스크 크기가 캡처와 같다. (데이터)

    골든에서 DB의 file_size 가 디스크 크기와 다른 이미지가 둘 있다(Roberta Johnson, Olivia Ava). 그대로 고정한다.
    """
    golden = load_golden('data_images.json')['images']
    actual = dump.images()
    assert [(i['id'], i['file_exists'], i['disk_size']) for i in actual] == \
        [(i['id'], i['file_exists'], i['disk_size']) for i in golden]
    assert all(i['file_exists'] for i in actual)


@pytest.mark.parametrize('expected', PAGES, ids=[p['url_path'] for p in PAGES])
def test_page_fields_match_golden(expected):
    """페이지마다 제목·slug·소개문·본문 블록(종류와 내용)·타입별 필드·하위 행이 캡처와 같다. (데이터)"""
    from django.apps import apps
    Page = apps.get_model('wagtailcore', 'Page')
    page = Page.objects.get(url_path=expected['url_path'])
    assert dump.page_summary(page) == expected


def test_page_body_block_kinds_per_type_are_recorded():
    """대표 페이지의 본문 블록 종류 목록이 그대로다(홈·블로그·빵·매장). (데이터)"""
    actual = {p['url_path']: [b['type'] for b in p['fields'].get('body', [])] for p in dump.all_pages()}
    golden = {p['url_path']: [b['type'] for b in p['fields'].get('body', [])] for p in PAGES}
    assert actual == golden
    assert any(kinds for kinds in actual.values())  # 본문이 있는 페이지가 실제로 있다


def test_site_locale_and_collections():
    """Site(호스트·포트·기본 사이트·루트 페이지)·언어·이미지 컬렉션이 그대로다. (데이터)"""
    golden = load_golden('data_site.json')
    actual = dump.site_settings()
    for key in ('sites', 'locales', 'collections'):
        assert actual[key] == golden[key], key


def test_snippets_tags_form_submission_and_users():
    """스니펫(저자·푸터 문구·원산지·재료·빵 종류)·태그·시드 문의 기록·관리자 계정이 그대로다. (데이터)"""
    golden = load_golden('data_site.json')
    actual = dump.snippets_and_misc()
    for key in ('people', 'footer_texts', 'countries', 'bread_ingredients', 'bread_types', 'tags',
                'form_submissions', 'redirects', 'users'):
        assert actual[key] == golden[key], key


def test_project_app_migration_history_is_preserved():
    """프로젝트 앱(base·blog·breads·locations)의 기존 마이그레이션 적용 기록이 남아 있다. (데이터)

    wagtail 앱의 목록은 승급에서 정당하게 바뀌므로(앱 라벨, 새 마이그레이션) 보지 않고, 새 마이그레이션이 더해지는 것도 허용한다.
    """
    golden = load_golden('data_migrations.json')['applied']
    actual = dump.migrations()
    for app in ('base', 'blog', 'breads', 'locations'):
        assert golden[app], app
        assert set(golden[app]) <= set(actual.get(app, [])), app
