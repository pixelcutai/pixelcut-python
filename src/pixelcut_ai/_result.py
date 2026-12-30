from __future__ import annotations

import os
from pathlib import Path

import httpx

from ._http import send


class PixelcutResult:
    """A finished image or video. Pixelcut deletes the file 24 hours after it was made.

    Attributes:
        url: Temporary download URL. Save the file instead of storing this.
    """

    def __init__(self, url: str) -> None:
        self.url = url

    def __repr__(self) -> str:
        return f"PixelcutResult(url={self.url!r})"

    def read(self) -> bytes:
        """Download the file into memory."""
        with httpx.Client(timeout=300, follow_redirects=True) as http:
            return send(http, "GET", self.url, max_retries=3, repeatable=True).content

    def save(self, path: str | os.PathLike[str]) -> None:
        """Download the file to ``path``, creating folders and replacing any existing file."""
        content = self.read()
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
