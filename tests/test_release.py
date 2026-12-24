"""What a release needs."""
import json
from pathlib import Path


def test_the_changelog_knows_this_version():
    version = json.loads(Path("custom_components/multiparcel/manifest.json").read_text())["version"]
    assert f"\n## {version}\n" in Path("CHANGELOG.md").read_text(encoding="utf-8")
