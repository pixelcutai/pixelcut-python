from __future__ import annotations

import os
import time
from collections.abc import Mapping
from types import TracebackType
from typing import Any, Literal
from urllib.parse import quote

import httpx

from . import _encoding as enc
from ._errors import PixelcutError
from ._http import send
from ._result import PixelcutResult
from ._types import (
    BackgroundImage,
    DropShadow,
    ImageInput,
    Margins,
    NaturalShadow,
    Scene,
    VideoFormat,
    VideoJobType,
    Watermark,
)
from ._version import __version__

POLL_INTERVAL = 2.0


class Pixelcut:
    """Client for the Pixelcut API.

    Args:
        api_key: Defaults to the ``PIXELCUT_API_KEY`` environment variable.
        timeout: Seconds to wait for a response.
        max_retries: How many times to retry a rate-limited request.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        timeout: float = 300,
        max_retries: int = 3,
        base_url: str = "https://api.developer.pixelcut.ai",
    ) -> None:
        api_key = api_key or os.environ.get("PIXELCUT_API_KEY")
        if not api_key:
            raise PixelcutError(
                "No API key. Get one at https://www.pixelcut.ai/developer-settings, "
                "then set PIXELCUT_API_KEY or pass api_key.",
                "missing_api_key",
            )
        self._max_retries = max_retries
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={
                "X-API-Key": api_key,
                "Accept": "application/json",
                "User-Agent": f"pixelcut-python/{__version__}",
            },
        )

    def close(self) -> None:
        """Close open connections. Not needed when using ``with Pixelcut() as pixelcut``."""
        self._http.close()

    def __enter__(self) -> Pixelcut:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def product_photo(
        self,
        image: ImageInput,
        *,
        size: int | tuple[int, int] | None = None,
        background: str | BackgroundImage | None = None,
        margin: str | Margins | None = None,
        shadow: Literal["natural", "drop"] | NaturalShadow | DropShadow | None = None,
        watermark: Watermark | None = None,
        format: Literal["png", "jpeg"] | None = None,
    ) -> PixelcutResult:
        """Turn a photo of a product into a catalog image.

        The background is removed and the product is centered on a canvas of the size you choose.

        Args:
            size: Output size in pixels, 64 to 6000 per side: one number for a square, or
                ``(width, height)``. Default 1024.
            background: Hex color, ``"transparent"``, or a ``BackgroundImage``. Default white.
            margin: Space around the product, such as ``"20%"`` (default) or ``"40px"``.
            shadow: ``"natural"`` is AI-generated, ``"drop"`` is a simple offset shadow.
            watermark: Logo to draw on top.
            format: Defaults to jpeg for a JPEG photo on a color or image background,
                otherwise png.
        """
        return self._edit(
            "/v1/product-photo",
            {"image": image},
            {
                "image_size": enc.size_field(size) if size is not None else None,
                "background": enc.background_field(background) if background else None,
                "margin": dict(vars(enc.margins(margin))) if margin else None,
                "shadow": enc.shadow_field(shadow) if shadow else None,
                "watermark": enc.watermark_field(watermark) if watermark else None,
                "output_format": format,
            },
        )

    def remove_background(
        self,
        image: ImageInput,
        *,
        shadow: bool | NaturalShadow = False,
        crop: bool = False,
        margin: str | Margins | None = None,
        format: Literal["png", "zip"] = "png",
    ) -> PixelcutResult:
        """Cut the subject out of an image.

        Args:
            shadow: Add an AI-generated shadow.
            crop: Crop to the subject.
            margin: Space around the subject when ``crop`` is on, such as ``"10%"``.
            format: ``"zip"`` holds the color image and the alpha mask as separate files.
        """
        sides = enc.margins(margin)
        shadow = NaturalShadow() if shadow is True else shadow
        return self._edit(
            "/v1/remove-background",
            {"image": image},
            {
                "format": format,
                "shadow": {"enabled": True, **enc.natural_shadow_field(shadow)} if shadow else None,
                "crop": crop or None,
                "margin": sides.all,
                "margin_left": sides.left,
                "margin_right": sides.right,
                "margin_top": sides.top,
                "margin_bottom": sides.bottom,
            },
        )

    def upscale(self, image: ImageInput, *, scale: Literal[2, 4] = 2) -> PixelcutResult:
        """Increase resolution by 2x or 4x, up to 6000x6000."""
        return self._edit("/v1/upscale", {"image": image}, {"scale": scale})

    def outpaint(
        self,
        image: ImageInput,
        *,
        left: int = 0,
        right: int = 0,
        top: int = 0,
        bottom: int = 0,
        creativity: float | None = None,
        format: Literal["jpeg", "png"] | None = None,
    ) -> PixelcutResult:
        """Extend an image past its edges with generated content.

        Args:
            left, right, top, bottom: Pixels to add on each side, 0 to 2000.
            creativity: 0 to 1. Higher is more inventive and less predictable.
            format: Default jpeg.
        """
        return self._edit(
            "/v1/outpaint",
            {"image": image},
            {
                "left": left,
                "right": right,
                "top": top,
                "bottom": bottom,
                "creativity": creativity,
                "output_format": format,
            },
        )

    def inpaint(
        self,
        image: ImageInput,
        mask: ImageInput,
        *,
        mode: Literal["fast", "generative"] | None = None,
    ) -> PixelcutResult:
        """Remove the area marked on a mask and fill it to match its surroundings.

        Args:
            mask: Same size as the image. White marks the area to remove.
            mode: Default fast.
        """
        return self._edit("/v1/inpaint", {"image": image, "mask": mask}, {"mode": mode})

    def generate_background(
        self,
        image: ImageInput,
        prompt: str | None = None,
        *,
        negative_prompt: str | None = None,
        scene: Scene | None = None,
    ) -> PixelcutResult:
        """Place the subject of an image in a new scene.

        Args:
            prompt: Describe the scene. Ignored when ``scene`` is set.
            negative_prompt: What to avoid.
            scene: A preset scene.
        """
        return self._edit(
            "/v1/generate-background",
            {"image": image},
            {"prompt": prompt, "negative_prompt": negative_prompt, "scene": scene},
        )

    def try_on(
        self,
        person: ImageInput,
        garment: ImageInput,
        *,
        preprocess_garment: bool = True,
        remove_background: bool = False,
    ) -> PixelcutResult:
        """Dress a person in a garment.

        Args:
            preprocess_garment: Cut the garment out of its photo first.
            remove_background: Remove the background from the result.
        """
        return self._edit(
            "/v1/try-on",
            {"person_image": person, "garment_image": garment},
            {
                "preprocess_garment": str(preprocess_garment).lower(),
                "remove_background": str(remove_background).lower(),
            },
        )

    def loop_video(
        self,
        image: ImageInput,
        *,
        prompt: str | None = None,
        duration: int | None = None,
        resolution: Literal["480p", "768p", "1080p"] | None = None,
        motion: Literal["subtle", "spin"] | None = None,
        audio: bool = True,
        timeout: float = 900,
    ) -> PixelcutResult:
        """Turn an image into a seamless looping MP4, and wait for it.

        Args:
            prompt: What should move.
            duration: Whole seconds, 5 to 15. Default 5.
            resolution: Default 768p.
            motion: ``"subtle"`` adds gentle movement, ``"spin"`` turns the subject all the
                way round. Default subtle.
            timeout: Seconds to wait for the video.
        """
        return self._video(
            "loop",
            {"image": image},
            {
                "prompt": prompt,
                "duration": duration,
                "resolution": resolution,
                "motion": motion,
                "include_audio": audio,
            },
            timeout,
        )

    def remove_video_background(
        self,
        url: str,
        *,
        background: str | None = None,
        format: VideoFormat | None = None,
        timeout: float = 900,
    ) -> PixelcutResult:
        """Remove the background from a video at a public URL, and wait for it.

        Args:
            background: Hex color or ``"transparent"``. Transparency needs ``webm_vp9``,
                ``mov_h265``, ``mov_proresks``, ``mkv_vp9`` or ``gif``. Default black.
            format: Default mp4_h264.
            timeout: Seconds to wait for the video.
        """
        return self._video(
            "remove-background",
            {},
            {
                "video_url": url,
                "background_color": enc.video_background_field(background),
                "output_format": format,
            },
            timeout,
        )

    def wait_for_video(
        self, type: VideoJobType, job_id: str, *, timeout: float = 900
    ) -> PixelcutResult:
        """Wait for a video job that has already started, such as one that timed out."""
        deadline = time.monotonic() + timeout
        path = f"/v1/video/{type}/job/{quote(job_id, safe='')}"
        while True:
            try:
                job = self._request("GET", path)
            except PixelcutError as error:
                error.job_id = job_id
                raise
            status = job.get("status")
            if status == "completed":
                return _to_result(job)
            if status not in ("pending", "running"):
                message = (job.get("error") or {}).get("message") or "The video could not be made"
                raise PixelcutError(message, "job_failed", job_id=job_id)
            if time.monotonic() + POLL_INTERVAL > deadline:
                raise PixelcutError(
                    f"The video was not ready within {timeout:g} seconds", "timeout", job_id=job_id
                )
            time.sleep(POLL_INTERVAL)

    def credits(self) -> int | None:
        """API credits left in your account, or None if you are billed by invoice."""
        remaining = self._request("GET", "/v1/credits").get("credits_remaining")
        return None if remaining is None else int(remaining)

    def _edit(
        self, path: str, images: Mapping[str, ImageInput], fields: Mapping[str, Any]
    ) -> PixelcutResult:
        return _to_result(self._request("POST", path, **enc.encode(images, fields)))

    def _video(
        self,
        type: VideoJobType,
        images: Mapping[str, ImageInput],
        fields: Mapping[str, Any],
        timeout: float,
    ) -> PixelcutResult:
        job = self._request("POST", f"/v1/video/{type}", **enc.encode(images, fields))
        if not job.get("job_id"):
            raise PixelcutError("The API did not return a job ID", "unexpected_response")
        return self.wait_for_video(type, job["job_id"], timeout=timeout)

    def _request(self, method: Literal["GET", "POST"], path: str, **kwargs: Any) -> dict[str, Any]:
        response = send(
            self._http,
            method,
            path,
            max_retries=self._max_retries,
            repeatable=method == "GET",
            **kwargs,
        )
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise PixelcutError("The API returned an unreadable response", "unexpected_response")
        return body


def _to_result(response: dict[str, Any]) -> PixelcutResult:
    if not response.get("result_url"):
        raise PixelcutError("The API did not return a result", "unexpected_response")
    return PixelcutResult(response["result_url"])
