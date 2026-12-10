"""DB 내용을 JSON으로 옮기는 함수 모음. 캡처 스크립트(capture/data.py)와 테스트(test_data.py)가 같이 쓴다.

앱 라벨(wagtailcore 등)과 클래스 위치(wagtail.core.* -> wagtail.*)가 승급에서 바뀌어도 돌도록
apps.get_model 과 속성 이름만 쓴다. 이 모듈은 Django 설정이 로드된 뒤에 import 한다.
"""
import datetime
import decimal
import json
import os

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.migrations.recorder import MigrationRecorder


def _model(label):
    app, name = label.split('.')
    return apps.get_model(app, name)


def norm(value):
    """값을 JSON으로 옮긴다. 모델 객체는 사용자가 보는 이름(페이지는 url_path, 이미지는 제목)으로 줄인다."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (datetime.date, datetime.time, datetime.datetime)):
        return value.isoformat()
    if hasattr(value, 'source'):  # RichText
        return value.source
    if hasattr(value, 'url_path'):  # Page
        return value.url_path
    if hasattr(value, 'get_rendition'):  # Image
        return 'image:' + value.title
    if hasattr(value, 'items'):  # StructValue
        return {k: norm(v) for k, v in value.items()}
    if hasattr(value, 'url') and not hasattr(value, 'pk'):  # EmbedValue
        return value.url
    if isinstance(value, (list, tuple)):
        return [norm(v) for v in value]
    return str(value)


def stream_blocks(stream):
    """StreamField 본문을 [{type, value}, ...] 로 옮긴다."""
    return [{'type': b.block_type, 'value': norm(b.value)} for b in stream]


def _own_fields(model, base_model):
    base = {f.name for f in base_model._meta.concrete_fields}
    return [f for f in model._meta.concrete_fields if f.name not in base and not f.primary_key and f.name != 'page_ptr']


def _child_rows(page):
    """ParentalKey 로 붙은 하위 행(영업시간, 저자, 태그, 폼 필드)."""
    from modelcluster.fields import ParentalKey

    out = {}
    for rel in type(page)._meta.related_objects:
        if not isinstance(rel.field, ParentalKey):
            continue
        if rel.get_accessor_name().startswith('wagtail_admin'):  # 관리자 댓글: 사용자에게 안 보이고 승급에서 바뀔 수 있다
            continue
        child_model = rel.related_model
        names = [f.name for f in child_model._meta.concrete_fields
                 if not f.primary_key and f.name != rel.field.name and f.name != 'sort_order']
        rows = list(getattr(page, rel.get_accessor_name()).all())
        rows.sort(key=lambda r: (getattr(r, 'sort_order', None) or 0, r.pk))
        out[rel.get_accessor_name()] = [{n: norm(getattr(r, n)) for n in names} for r in rows]
    return out


def page_summary(page):
    """페이지 하나(구체 타입)의 사용자에게 보이는 필드 값."""
    Page = _model('wagtailcore.Page')
    page = page.specific
    data = {
        'type': type(page).__name__,
        'title': page.title,
        'slug': page.slug,
        'url_path': page.url_path,
        'live': page.live,
        'show_in_menus': page.show_in_menus,
        'seo_title': page.seo_title,
        'search_description': page.search_description,
        'locale': page.locale.language_code,
        'fields': {},
        'm2m': {},
        'children': _child_rows(page),
    }
    for f in _own_fields(type(page), Page):
        value = getattr(page, f.name)
        if f.__class__.__name__ == 'StreamField':
            data['fields'][f.name] = stream_blocks(value)
        else:
            data['fields'][f.name] = norm(value)
    for f in type(page)._meta.many_to_many:
        data['m2m'][f.name] = sorted(str(o) for o in getattr(page, f.name).all())
    return data


def all_pages():
    Page = _model('wagtailcore.Page')
    return [page_summary(p) for p in Page.objects.order_by('path')]


def tree():
    Page = _model('wagtailcore.Page')
    return [
        {'path': p.path, 'depth': p.depth, 'url_path': p.url_path, 'title': p.title, 'slug': p.slug,
         'live': p.live, 'type': type(p.specific).__name__}
        for p in Page.objects.order_by('path')
    ]


def counts():
    Page = _model('wagtailcore.Page')
    Image = _model('wagtailimages.Image')
    Document = _model('wagtaildocs.Document')
    Tag = _model('taggit.Tag')
    by_type = {}
    for p in Page.objects.select_related('content_type'):
        key = f'{p.content_type.app_label}.{p.content_type.model}'
        by_type[key] = by_type.get(key, 0) + 1
    return {
        'pages_total': Page.objects.count(),
        'pages_live': Page.objects.filter(live=True).count(),
        'images': Image.objects.count(),
        'documents': Document.objects.count(),
        'tags': Tag.objects.count(),
        'pages_by_type': by_type,
    }


def images():
    Image = _model('wagtailimages.Image')
    rows = []
    for img in Image.objects.order_by('id'):
        path = img.file.path
        exists = os.path.exists(path)
        rows.append({
            'id': img.id,
            'title': img.title,
            'file': img.file.name,
            'file_size': img.file_size,
            'width': img.width,
            'height': img.height,
            'tags': sorted(img.tags.names()),
            'collection': img.collection.name,
            'file_exists': exists,
            'disk_size': os.path.getsize(path) if exists else None,
        })
    return rows


def site_settings():
    Site = _model('wagtailcore.Site')
    Locale = _model('wagtailcore.Locale')
    Collection = _model('wagtailcore.Collection')
    return {
        'sites': [
            {'hostname': s.hostname, 'port': s.port, 'is_default_site': s.is_default_site,
             'site_name': s.site_name, 'root_page': s.root_page.url_path}
            for s in Site.objects.order_by('id')
        ],
        'locales': sorted(Locale.objects.values_list('language_code', flat=True)),
        'collections': [{'name': c.name, 'depth': c.depth} for c in Collection.objects.order_by('path')],
    }


def _form_data(submission):
    data = submission.form_data
    return json.loads(data) if isinstance(data, str) else dict(data)


def snippets_and_misc():
    """스니펫류와 기타 테이블 행 수·내용."""
    People = _model('base.People')
    FooterText = _model('base.FooterText')
    Country = _model('breads.Country')
    BreadIngredient = _model('breads.BreadIngredient')
    BreadType = _model('breads.BreadType')
    Tag = _model('taggit.Tag')
    FormSubmission = _model('wagtailforms.FormSubmission')
    Redirect = _model('wagtailredirects.Redirect')
    User = get_user_model()
    return {
        'people': [f'{p.first_name}|{p.last_name}|{p.job_title}|{norm(p.image)}' for p in People.objects.order_by('id')],
        'footer_texts': [f.body for f in FooterText.objects.order_by('id')],
        'countries': [c.title for c in Country.objects.order_by('id')],
        'bread_ingredients': [i.name for i in BreadIngredient.objects.order_by('id')],
        'bread_types': [t.title for t in BreadType.objects.order_by('id')],
        'tags': sorted(t.name for t in Tag.objects.all()),
        'form_submissions': [
            {'page': s.page.url_path, 'form_data': _form_data(s)}
            for s in FormSubmission.objects.order_by('id')
        ],
        'redirects': Redirect.objects.count(),
        'users': [{'username': u.username, 'is_superuser': u.is_superuser, 'is_active': u.is_active}
                  for u in User.objects.order_by('id')],
    }


def migrations():
    """앱 라벨 -> 적용된 마이그레이션 이름(정렬). 참고용 골든. 승급에서 정당하게 바뀌므로 프로젝트 앱만 비교한다."""
    out = {}
    for m in MigrationRecorder.Migration.objects.all():
        out.setdefault(m.app, []).append(m.name)
    return {app: sorted(names) for app, names in sorted(out.items())}
