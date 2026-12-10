"""data 영역 골든 캡처. 실행: python -m tests.capture.data  (저장소 루트, legacy 환경)

DB 복사본(골든 DB)을 읽어 tests/golden/data_*.json 으로 저장한다. 현재 판(2.16)에서 1회만 실행한다.
"""
from tests.capture._env import env_info
from tests.capture import data_dump as d
from tests.helpers import save_golden

env = env_info()

save_golden('data_counts.json', {'env': env, **d.counts()})
save_golden('data_tree.json', {'env': env, 'tree': d.tree()})
save_golden('data_images.json', {'env': env, 'images': d.images()})
save_golden('data_pages.json', {'env': env, 'pages': d.all_pages()})
save_golden('data_site.json', {'env': env, **d.site_settings(), **d.snippets_and_misc()})
save_golden('data_migrations.json', {'env': env, 'applied': d.migrations()})
print('saved data_*.json')
