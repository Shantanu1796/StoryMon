from pathlib import Path

import pytest

from app.storage.photos import LocalPhotoStorage


def test_local_storage_writes_variants_and_deletes(tmp_path: Path):
    storage = LocalPhotoStorage(str(tmp_path))
    storage.save_original("user/photo", ".jpg", b"original")
    storage.save_derived("user/photo", "thumb.webp", b"thumb")
    assert storage.path("user/photo", "original.jpg").read_bytes() == b"original"
    assert storage.path("user/photo", "thumb.webp").read_bytes() == b"thumb"
    storage.delete("user/photo")
    assert not storage.path("user/photo", "thumb.webp").exists()


def test_local_storage_rejects_escape(tmp_path: Path):
    storage = LocalPhotoStorage(str(tmp_path))
    with pytest.raises(ValueError):
        storage.path("../outside", "x")
