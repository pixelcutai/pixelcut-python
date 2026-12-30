from __future__ import annotations

import os
from dataclasses import dataclass
from typing import IO, Literal, TypeAlias

ImageInput: TypeAlias = str | os.PathLike[str] | bytes | IO[bytes]
"""A local file path, an http(s) URL, bytes, or an open binary file."""


@dataclass(frozen=True, kw_only=True)
class Margins:
    """Space per side, such as ``"20%"`` or ``"40px"``. A side overrides ``all``."""

    all: str | None = None
    left: str | None = None
    right: str | None = None
    top: str | None = None
    bottom: str | None = None


@dataclass(frozen=True, kw_only=True)
class LightSource:
    """Where the light comes from. Leave it out to have it estimated from the photo.

    ``size`` is 0 to 1 (larger is softer), ``x`` and ``y`` are -1 to 1, ``z`` is 0 to 2.
    """

    size: float
    x: float
    y: float
    z: float


@dataclass(frozen=True, kw_only=True)
class NaturalShadow:
    """An AI-generated shadow. ``opacity`` is 0 to 1."""

    opacity: float | None = None
    light_source: LightSource | None = None


@dataclass(frozen=True, kw_only=True)
class DropShadow:
    """A simple offset shadow.

    ``horizontal`` and ``vertical`` are -100 to 100, ``blur`` is 0 to 100, ``opacity`` is 0 to 1
    and ``color`` is a hex color.
    """

    horizontal: float | None = None
    vertical: float | None = None
    blur: float | None = None
    color: str | None = None
    opacity: float | None = None


@dataclass(frozen=True, kw_only=True)
class BackgroundImage:
    """An image behind the product. ``color`` fills the gaps around a ``contain`` image."""

    url: str
    fit: Literal["cover", "contain", "stretch"] | None = None
    color: str | None = None


@dataclass(frozen=True, kw_only=True)
class Watermark:
    """A logo drawn on top.

    ``scale`` is the logo's width as a fraction of the canvas, 0.01 to 1. Set
    ``remove_background`` for a logo that isn't already transparent.
    """

    url: str
    position: Literal["top_left", "top_right", "bottom_left", "bottom_right", "center"] | None = (
        None
    )
    scale: float | None = None
    opacity: float | None = None
    margin: str | None = None
    remove_background: bool | None = None


Scene: TypeAlias = Literal["marble", "wood", "industrial", "linen", "brick", "counter"]
VideoFormat: TypeAlias = Literal[
    "mp4_h264",
    "mp4_h265",
    "webm_vp9",
    "mov_h265",
    "mov_proresks",
    "mkv_h264",
    "mkv_h265",
    "mkv_vp9",
    "gif",
]
VideoJobType: TypeAlias = Literal["loop", "remove-background"]
