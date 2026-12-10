"""화면 고정(request.md 완료 조건 "화면이 원본과 같다").

골든: tests/golden/visual_screens/<화면>-<desktop|mobile>.png 와 tests/golden/visual_screens.json
      (python -m tests.capture.visual 로 1단계에서 캡처). 촬영 절차는 그 스크립트의 shoot()와 같다.

비교 규칙(compare): 크기(너비x높이)가 같아야 한다. 같은 크기에서 두 이미지를 8x8 칸으로 평균 낸 뒤,
어떤 채널이든 칸 평균 차이가 BLOCK_DIFF_MAX(16/255)를 넘는 칸을 "다른 칸"으로 센다. 다른 칸이 MAX_BAD_BLOCKS(3)개를 넘으면 실패.
- 칸 평균을 쓰는 이유: 글자 가장자리 안티앨리어싱·사진 썸네일의 미세한 화소 차이(Pillow/Chromium 판 차이)는 평균에서 지워지고,
  메뉴·로고·글줄·이미지가 사라지거나 본문이 밀리는 것은 평균을 크게 바꾸기 때문이다.
- 근거 수치는 notes/step-1-parts/visual.md 와 아래 단위 테스트(가공한 골든으로 비교 함수를 검증)에 있다.
"""
import io
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from tests.helpers import GOLDEN_DIR, load_golden

META = load_golden('visual_screens.json')
SHOT_DIR = GOLDEN_DIR / 'visual_screens'
SCREENS = [(s['name'], s['path']) for s in META['screens']]
VIEWPORTS = META['viewports']

BLOCK = 8
BLOCK_DIFF_MAX = 16
MAX_BAD_BLOCKS = 3

OPEN_TEXT = 'This location is currently open'
CLOSED_TEXT = 'Sorry, this location is currently closed'


# ------------------------------------------------------------------ 비교 함수

def load_png(data):
    return Image.open(io.BytesIO(data) if isinstance(data, bytes) else data).convert('RGB')


def compare(actual, golden):
    """두 RGB 이미지를 비교해 {same_size, bad_blocks, max_block_diff}를 돌려준다."""
    if actual.size != golden.size:
        return {'same_size': False, 'actual_size': actual.size, 'golden_size': golden.size,
                'bad_blocks': None, 'max_block_diff': None}
    d = ImageChops.difference(actual.reduce(BLOCK), golden.reduce(BLOCK))
    r, g, b = d.split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), b)
    hist = worst.histogram()
    return {'same_size': True, 'bad_blocks': sum(hist[BLOCK_DIFF_MAX + 1:]), 'max_block_diff': worst.getextrema()[1]}


def same_screen(result):
    return result['same_size'] and result['bad_blocks'] <= MAX_BAD_BLOCKS


# ------------------------------------------------------------------ 골든 점검

def test_golden_files_complete_and_sizes_match_metadata():
    """골든 PNG가 화면×뷰포트 전부 있고 크기가 캡처 기록과 같다(골든이 빠지거나 바뀌면 실패). [화면이 원본과 같다]"""
    for name, _ in SCREENS:
        for vp in VIEWPORTS:
            f = SHOT_DIR / f'{name}-{vp}.png'
            assert f.exists(), f
            assert list(Image.open(f).size) == META['png_size'][f'{name}-{vp}']


# ------------------------------------------------------------------ 실제 화면 vs 골든

def shoot(browser, base_url, path, viewport):
    """tests/capture/visual.py 의 shoot()와 같은 절차로 한 화면을 PNG(bytes)로 찍는다."""
    ctx = browser.new_context(viewport=viewport, device_scale_factor=1, locale='en-US', reduced_motion='reduce')
    page = ctx.new_page()

    def route(r):
        req = r.request
        if not req.url.startswith(base_url):  # 외부(Google Maps 등)는 막는다
            return r.abort()
        if req.resource_type == 'document':  # 서버 시각에 따라 바뀌는 매장 영업 문구를 고정한다
            resp = r.fetch()
            return r.fulfill(response=resp, body=resp.text().replace(CLOSED_TEXT, OPEN_TEXT))
        return r.continue_()

    page.route('**/*', route)
    page.goto(base_url + path, wait_until='load')
    page.wait_for_load_state('networkidle')
    page.evaluate('document.fonts.ready')
    png = page.screenshot(full_page=True, animations='disabled')
    ctx.close()
    return png


@pytest.mark.browser
@pytest.mark.parametrize('vp', list(VIEWPORTS))
@pytest.mark.parametrize('name,path', SCREENS, ids=[n for n, _ in SCREENS])
def test_screen_matches_golden_screenshot(bakery_server, browser, tmp_path, name, path, vp):
    """주요 화면(홈·블로그·빵·매장·갤러리·소개·문의·검색·404)을 데스크톱·모바일로 찍은 전체 페이지 모습이 골든과 같다. [화면이 원본과 같다]"""
    png = shoot(browser, bakery_server, path, VIEWPORTS[vp])
    golden = load_png(SHOT_DIR / f'{name}-{vp}.png')
    result = compare(load_png(png), golden)
    if not same_screen(result):
        (tmp_path / f'{name}-{vp}-actual.png').write_bytes(png)  # 실패 시 확인용
    assert same_screen(result), f'{name}-{vp}: {result} (실제 화면: {tmp_path})'


# ------------------------------------------------------------------ 비교 함수 자체 검증(앱 코드를 바꾸지 않는다)
# 골든 PNG를 가공해 "허용해야 하는 잡음"은 통과시키고 "깨진 화면"은 실패시키는지 확인한다.

def _golden(name):
    return load_png(SHOT_DIR / f'{name}.png')


def _jpeg(im, q):
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=q)
    return load_png(buf.getvalue())


def _shift(im, dx, dy):
    out = Image.new('RGB', im.size, (255, 255, 255))
    out.paste(im, (dx, dy))
    return out


def _paint(im, box, color=None):
    """box 영역을 색으로 덮는다. 색을 안 주면 box 왼쪽 위 바깥 화소 색을 쓴다(배경에 가깝다)."""
    out = im.copy()
    ImageDraw.Draw(out).rectangle(box, fill=color or im.getpixel((max(box[0] - 2, 0), max(box[1] - 2, 0))))
    return out


NOISE = {
    'identical': lambda im: im,
    'jpeg_q75_recompression': lambda im: _jpeg(im, 75),   # 사진 썸네일 인코딩 차이를 거칠게 흉내
    'gaussian_blur_0.5px': lambda im: im.filter(ImageFilter.GaussianBlur(0.5)),  # 글자 안티앨리어싱 차이를 거칠게 흉내
    'subpixel_shift_0.5px': lambda im: im.resize(im.size, Image.BILINEAR, box=(0, 0, im.size[0] - 0.5, im.size[1])),
}


@pytest.mark.parametrize('noise', NOISE)
@pytest.mark.parametrize('name', ['about-desktop', 'home-desktop', 'bread-mobile', 'search-desktop', 'location-mobile'])
def test_compare_tolerates_rendering_noise(name, noise):
    """[비교 함수 검증] 미세한 렌더링 잡음(JPEG 재인코딩, 흐림, 0.5px 이동)은 같은 화면으로 본다."""
    g = _golden(name)
    result = compare(NOISE[noise](g), g)
    assert same_screen(result), result


def _breakages(name, g):
    w, h = g.size
    return {
        'content_pushed_down_20px': _shift(g, 0, 20),
        'content_shifted_1px_sideways': _shift(g, 1, 0),
        'page_longer_by_30px': Image.new('RGB', (w, h + 30), (255, 255, 255)),
        'menu_removed': _paint(g, (0, 75, w, 118)) if w >= 1000 else _paint(g, (w - 70, 20, w - 5, 60)),
        'logo_removed': _paint(g, (30, 15, 290, 60)),
        'one_text_line_removed': _paint(g, (30, h // 2, w // 2, h // 2 + 30), (240, 238, 235)),
        'image_blanked': _paint(g, (0, 160, w, 360), (255, 255, 255)),
    }


BREAKS = ['content_pushed_down_20px', 'content_shifted_1px_sideways', 'page_longer_by_30px', 'menu_removed',
          'logo_removed', 'one_text_line_removed', 'image_blanked']


@pytest.mark.parametrize('breakage', BREAKS)
@pytest.mark.parametrize('name', ['about-desktop', 'home-desktop', 'bread-mobile', 'search-desktop', 'location-mobile'])
def test_compare_detects_layout_breakage(name, breakage):
    """[비교 함수 검증] 메뉴·로고·글줄·이미지가 사라지거나 본문이 밀리거나 길이가 달라지면 다른 화면으로 본다."""
    g = _golden(name)
    broken = _breakages(name, g)[breakage]
    result = compare(broken, g)
    assert not same_screen(result), result


def test_compare_detects_mobile_hamburger_removed():
    """[비교 함수 검증] 모바일 홈에서 ☰ 단추(오른쪽 위)만 지워져도 다른 화면으로 본다. [메뉴: ☰]"""
    g = _golden('home-mobile')
    broken = _paint(g, (g.size[0] - 90, 5, g.size[0] - 5, 45))
    result = compare(broken, g)
    assert result['bad_blocks'] is not None and not same_screen(result), result
