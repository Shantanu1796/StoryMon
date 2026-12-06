from pathlib import Path
from typing import Protocol

from app.core.config import settings


class PhotoStorage(Protocol):
    def save_original(self, key: str, ext: str, data: bytes) -> None: ...

    def save_derived(self, key: str, filename: str, data: bytes) -> None: ...

    def path(self, key: str, filename: str) -> Path: ...

    def delete(self, key: str) -> None: ...


class LocalPhotoStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _directory(self, key: str) -> Path:
        directory = (self.root / key).resolve()
        if not directory.is_relative_to(self.root):
            raise ValueError("Storage key escapes the photo root")
        return directory

    def save_original(self, key: str, ext: str, data: bytes) -> None:
        directory = self._directory(key)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"original{ext}").write_bytes(data)

    def save_derived(self, key: str, filename: str, data: bytes) -> None:
        directory = self._directory(key)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / filename).write_bytes(data)

    def path(self, key: str, filename: str) -> Path:
        return self._directory(key) / filename

    def delete(self, key: str) -> None:
        directory = self._directory(key)
        if directory.exists():
            for child in directory.iterdir():
                child.unlink()
            directory.rmdir()


def get_photo_storage() -> PhotoStorage:
    return LocalPhotoStorage(settings.photo_storage_dir)
