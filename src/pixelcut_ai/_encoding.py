"""Convert friendly arguments into the request the API expects."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ._errors import PixelcutError
from ._types import (
    BackgroundImage,
    DropShadow,
    ImageInput,
    LightSource,
    Margins,
    NaturalShadow,
    Watermark,
)


def encode(images: Mapping[str, ImageInput], fields: Mapping[str, Any]) -> dict[str, Any]:
    """Build httpx arguments: JSON when every image is a URL, otherwise a file upload."""
    values = drop_none(fields)
    files = {}
    for name, image in images.items():
        if isinstance(image, str) and is_url(image):
            values[f"{name}_url"] = image
        else:
            content = _read(image)
            files[name] = (name, content, detect_type(content))
    if not files:
        return {"json": values}
    return {"data": {name: _form_value(value) for name, value in values.items()}, "files": files}


def is_url(value: str) -> bool:
    return re.match(r"https?://", value, re.IGNORECASE) is not None


def detect_type(content: bytes) -> str:
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG"):
        return "image/png"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    if content[4:8] == b"ftyp":
        brand = content[8:12]
        if brand.startswith(b"avi"):
            return "image/avif"
        if brand.startswith(b"he"):
            return "image/heic"
        if brand in (b"mif1", b"msf1"):
            return "image/heif"
    return "application/octet-stream"


def drop_none(fields: Mapping[str, Any]) -> dict[str, Any]:
    return {
        name: drop_none(value) if isinstance(value, dict) else value
        for name, value in fields.items()
        if value is not None
    }


def size_field(size: int | tuple[int, int]) -> dict[str, int]:
    width, height = (size, size) if isinstance(size, int) else size
    return {"width": width, "height": height}


def margins(margin: str | Margins | None) -> Margins:
    if isinstance(margin, Margins):
        return margin
    return Margins(all=margin)


def background_field(background: str | BackgroundImage) -> dict[str, Any]:
    if isinstance(background, BackgroundImage):
        return {
            "mode": "Image",
            "image_url": background.url,
            "image_fit": background.fit,
            "color": background.color and parse_color(background.color),
        }
    if background.lower() == "transparent":
        return {"mode": "Transparent"}
    return {"mode": "Color", "color": parse_color(background)}


def video_background_field(background: str | None) -> str | None:
    if background is None or background.lower() == "transparent":
        return background and background.lower()
    return f"#{_parse_hex(background)}"


def shadow_field(shadow: str | NaturalShadow | DropShadow) -> dict[str, Any]:
    if shadow == "natural":
        shadow = NaturalShadow()
    elif shadow == "drop":
        shadow = DropShadow()
    if isinstance(shadow, NaturalShadow):
        return {"type": "Generative", "generative": natural_shadow_field(shadow)}
    if isinstance(shadow, DropShadow):
        color = shadow.color and parse_color(shadow.color)
        return {"type": "Drop", "drop": {**vars(shadow), "color": color}}
    raise PixelcutError('shadow must be "natural" or "drop"', "invalid_parameter")


def natural_shadow_field(shadow: NaturalShadow) -> dict[str, Any]:
    light = shadow.light_source and _light_field(shadow.light_source)
    return {"opacity": shadow.opacity, "light_source": light}


def watermark_field(watermark: Watermark) -> dict[str, Any]:
    fields = dict(vars(watermark))
    return {"image_url": fields.pop("url"), **fields}


def parse_color(value: str) -> dict[str, int]:
    red, green, blue = bytes.fromhex(_parse_hex(value))
    return {"r": red, "g": green, "b": blue}


def _parse_hex(value: str) -> str:
    digits = value.removeprefix("#")
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", digits):
        raise PixelcutError(f'"{value}" is not a hex color such as "#ffffff"', "invalid_parameter")
    return digits


def _light_field(light: LightSource) -> dict[str, Any]:
    return {"size": light.size, "position": {"x": light.x, "y": light.y, "z": light.z}}


def _read(image: ImageInput) -> bytes:
    if isinstance(image, bytes):
        return image
    if isinstance(image, (str, os.PathLike)):
        return Path(image).read_bytes()
    return image.read()


def _form_value(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value)
