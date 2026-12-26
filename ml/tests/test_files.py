"""A model file that is not the one training wrote is never loaded."""

import pytest

from foresight_ml import files


def test_a_sealed_folder_opens_with_what_was_recorded(tmp_path):
    (tmp_path / "trees.txt.gz").write_bytes(b"model")
    files.seal(tmp_path, {"levels": [0.5]}, ["trees.txt.gz"])

    assert files.opened(tmp_path)["levels"] == [0.5]


def test_a_changed_model_file_is_refused(tmp_path):
    (tmp_path / "trees.txt.gz").write_bytes(b"model")
    files.seal(tmp_path, {}, ["trees.txt.gz"])
    (tmp_path / "trees.txt.gz").write_bytes(b"something else")

    with pytest.raises(RuntimeError, match="not the one that was trained"):
        files.opened(tmp_path)
