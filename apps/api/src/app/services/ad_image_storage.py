import os
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path


class AdImageStorage(ABC):
    @abstractmethod
    def save(self, *, storage_key: str, content: bytes) -> None: ...

    @abstractmethod
    def read(self, storage_key: str) -> bytes: ...

    @abstractmethod
    def delete(self, storage_key: str) -> None: ...


class LocalAdImageStorage(AdImageStorage):
    def __init__(self, media_root: str | Path) -> None:
        self._media_root = Path(media_root).resolve()

    def save(self, *, storage_key: str, content: bytes) -> None:
        destination = self._path_for(storage_key)
        destination.parent.mkdir(parents=True, exist_ok=True)

        temporary_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as file:
                temporary_name = file.name
                file.write(content)
            os.replace(temporary_name, destination)
        finally:
            if temporary_name is not None:
                Path(temporary_name).unlink(missing_ok=True)

    def read(self, storage_key: str) -> bytes:
        return self._path_for(storage_key).read_bytes()

    def delete(self, storage_key: str) -> None:
        path = self._path_for(storage_key)
        path.unlink(missing_ok=True)
        parent = path.parent
        if parent != self._media_root:
            try:
                parent.rmdir()
            except OSError:
                pass

    def _path_for(self, storage_key: str) -> Path:
        path = (self._media_root / storage_key).resolve()
        if not path.is_relative_to(self._media_root):
            raise ValueError("invalid ad image storage key")
        return path
