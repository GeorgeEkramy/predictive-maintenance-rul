import tomllib
from pathlib import Path

import foresight_ml


def test_the_version_is_the_one_the_package_is_built_with():
    project = tomllib.loads((Path(__file__).parents[2] / "pyproject.toml").read_text(encoding="utf-8"))
    assert foresight_ml.__version__ == project["project"]["version"]
