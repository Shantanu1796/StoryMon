from pathlib import Path

from app.core.config import settings


class StorybookStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Storybook storage key escapes the root")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def path(self, key: str) -> Path:
        return self._resolve(key)

    def delete(self, key: str) -> None:
        path = self._resolve(key)
        if path.exists():
            path.unlink()

    def delete_storybook(self, storybook_id: str) -> None:
        directory = self._resolve(storybook_id)
        if directory.is_dir():
            for child in directory.iterdir():
                child.unlink()
            directory.rmdir()

    @staticmethod
    def page_key(storybook_id: str, page_number: int) -> str:
        return f"{storybook_id}/page-{page_number}.png"


def get_storybook_storage() -> StorybookStorage:
    return StorybookStorage(settings.storybook_storage_dir)
