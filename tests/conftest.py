import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAMPLES = ROOT / 'samples'


@pytest.fixture(scope='session')
def sample_resume() -> str:
    return (SAMPLES / 'sample_resume.txt').read_text(encoding='utf-8')


@pytest.fixture(scope='session')
def sample_jd() -> str:
    return (SAMPLES / 'sample_jd.txt').read_text(encoding='utf-8')


@pytest.fixture(scope='session')
def sample_pdf() -> bytes:
    return (SAMPLES / 'sample_resume.pdf').read_bytes()


@pytest.fixture()
def client():
    from app import app

    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client
