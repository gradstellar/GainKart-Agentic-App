from datetime import date
from pathlib import Path

import pytest

from gainkart.core.config import LIST_WORKFLOW, SCAN_WORKFLOW, load_profile, load_settings
from gainkart.core.llm.fake import FakeBackend

ROOT = Path(__file__).resolve().parents[1]
MONDAY = date(2026, 11, 30)


@pytest.fixture
def settings(tmp_path):
    return load_settings(ROOT, SCAN_WORKFLOW, backend="fake", data_root=tmp_path)    # runs and toggles go to tmp


@pytest.fixture
def list_settings(tmp_path):
    return load_settings(ROOT, LIST_WORKFLOW, data_root=tmp_path)


@pytest.fixture
def profile(settings):
    return load_profile(settings.skill_dir, settings.data_dir)


@pytest.fixture
def fake():
    return FakeBackend()
