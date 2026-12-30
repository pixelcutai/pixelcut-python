"""Official Python library for the Pixelcut API."""

from ._client import Pixelcut
from ._errors import PixelcutError
from ._result import PixelcutResult
from ._types import (
    BackgroundImage,
    DropShadow,
    ImageInput,
    LightSource,
    Margins,
    NaturalShadow,
    Watermark,
)
from ._version import __version__

__all__ = [
    "BackgroundImage",
    "DropShadow",
    "ImageInput",
    "LightSource",
    "Margins",
    "NaturalShadow",
    "Pixelcut",
    "PixelcutError",
    "PixelcutResult",
    "Watermark",
    "__version__",
]
