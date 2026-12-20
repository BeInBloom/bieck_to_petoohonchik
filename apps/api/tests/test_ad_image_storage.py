from pathlib import Path

import pytest

from app.services.ad_image_storage import LocalAdImageStorage


def test_local_storage_persists_content_between_instances(tmp_path: Path) -> None:
    first_process = LocalAdImageStorage(tmp_path)
    storage_key = "ads/17/image.png"
    content = b"\x89PNG\r\n\x1a\ncontent"

    first_process.save(storage_key=storage_key, content=content)
    second_process = LocalAdImageStorage(tmp_path)

    assert second_process.read(storage_key) == content

    second_process.delete(storage_key)
    assert not (tmp_path / storage_key).exists()
    second_process.delete(storage_key)


def test_local_storage_rejects_paths_outside_media_root(tmp_path: Path) -> None:
    storage = LocalAdImageStorage(tmp_path)

    with pytest.raises(ValueError, match="storage key"):
        storage.read("../outside.png")
