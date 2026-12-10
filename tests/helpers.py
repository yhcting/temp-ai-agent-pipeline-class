"""테스트와 캡처 스크립트가 함께 쓰는 도구."""
import json
from pathlib import Path

from bs4 import BeautifulSoup

TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
GOLDEN_DIR = TESTS_DIR / 'golden'


def load_golden(name):
    """tests/golden/<name> 의 JSON을 읽는다."""
    return json.loads((GOLDEN_DIR / name).read_text(encoding='utf-8'))


def save_golden(name, data):
    """캡처 스크립트 전용. 테스트에서 호출하지 않는다."""
    path = GOLDEN_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def soup(response):
    return BeautifulSoup(response.content.decode('utf-8'), 'html.parser')


def text(node):
    """노드의 보이는 글자를 공백 하나로 정리해 돌려준다."""
    return ' '.join(node.get_text(' ').split()) if node is not None else ''
