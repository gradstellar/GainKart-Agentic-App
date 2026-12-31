import subprocess

from gainkart.cli import init_profile
from gainkart.core.config import load_profile
from gainkart.core.config.profile import PRIVATE_FILES, private_dir
from tests.conftest import ROOT


def test_samples_are_used_without_private_files(settings):
    p = load_profile(settings.skill_dir, settings.data_dir)
    assert "140 g protein" in p.diet_plan
    assert p.cards()


def test_private_file_replaces_only_its_own_sample(settings):
    d = private_dir(settings.skill_dir, settings.data_dir)
    d.mkdir(parents=True)
    (d / "diet_plan.md").write_text("My real plan")
    (d / "offers.yaml").write_text("cards: [{id: mine, name: Mine, offers: []}]")
    p = load_profile(settings.skill_dir, settings.data_dir)
    assert p.diet_plan == "My real plan"
    assert [c["id"] for c in p.cards()] == ["mine"] and p.passes() == []      # replaced, not merged
    assert p.stores == load_profile(settings.skill_dir, settings.data_dir / "empty").stores


def test_init_profile_copies_and_never_overwrites(settings):
    d = private_dir(settings.skill_dir, settings.data_dir)
    d.mkdir(parents=True)
    (d / "diet_plan.md").write_text("My real plan")
    init_profile(settings)
    assert {f.name for f in d.iterdir()} == set(PRIVATE_FILES)
    assert (d / "diet_plan.md").read_text() == "My real plan"


def test_git_ignores_the_private_folder():
    for name in PRIVATE_FILES:
        r = subprocess.run(["git", "check-ignore", "-q", f"data/profiles/me/{name}"], cwd=ROOT, check=False)
        assert r.returncode == 0, name
