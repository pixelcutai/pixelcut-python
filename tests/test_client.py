from __future__ import annotations

import io
import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest
from conftest import JPEG, FakeApi

from pixelcut_ai import (
    BackgroundImage,
    DropShadow,
    LightSource,
    Margins,
    NaturalShadow,
    Pixelcut,
    PixelcutError,
    Watermark,
    __version__,
)

IMAGE = "https://example.com/mug.jpg"


def test_version_matches_the_package() -> None:
    assert version("pixelcut-ai") == __version__


def test_missing_api_key_says_where_to_get_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PIXELCUT_API_KEY", raising=False)
    with pytest.raises(PixelcutError, match="developer-settings") as error:
        Pixelcut()
    assert error.value.code == "missing_api_key"


def test_urls_are_sent_as_json(api: FakeApi) -> None:
    api.client().product_photo(
        IMAGE,
        size=2000,
        background="#f0a",
        margin="7%",
        shadow=DropShadow(color="#102030"),
        watermark=Watermark(url="https://example.com/logo.png", remove_background=True),
        format="jpeg",
    )
    request = api.requests[0]
    assert request.path == "/v1/product-photo"
    assert request.headers["X-API-Key"] == "test-key"
    assert request.headers["Accept"] == "application/json"
    assert request.json == {
        "image_url": IMAGE,
        "image_size": {"width": 2000, "height": 2000},
        "background": {"mode": "Color", "color": {"r": 255, "g": 0, "b": 170}},
        "margin": {"all": "7%"},
        "shadow": {"type": "Drop", "drop": {"color": {"r": 16, "g": 32, "b": 48}}},
        "watermark": {"image_url": "https://example.com/logo.png", "remove_background": True},
        "output_format": "jpeg",
    }


def test_paths_bytes_and_files_are_uploaded_with_the_right_type(
    api: FakeApi, tmp_path: Path
) -> None:
    path = tmp_path / "mug.jpg"
    path.write_bytes(JPEG)
    inputs: list[Any] = [path, str(path), JPEG, io.BytesIO(JPEG)]
    for image in inputs:
        api.client().product_photo(image, size=(800, 600), background="transparent")
        request = api.requests[-1]
        assert request.files["image"] == ("image/jpeg", JPEG)
        assert json.loads(request.form["image_size"]) == {"width": 800, "height": 600}
        assert json.loads(request.form["background"]) == {"mode": "Transparent"}
        assert "margin" not in request.form


def test_product_photo_shadow_and_background_image(api: FakeApi) -> None:
    api.client().product_photo(
        IMAGE,
        background=BackgroundImage(url="https://example.com/bg.jpg", fit="contain", color="#fff"),
        shadow=NaturalShadow(light_source=LightSource(size=0.3, x=0, y=-0.5, z=1)),
        margin=Margins(all="10%", bottom="40px"),
    )
    assert api.requests[0].json == {
        "image_url": IMAGE,
        "background": {
            "mode": "Image",
            "image_url": "https://example.com/bg.jpg",
            "image_fit": "contain",
            "color": {"r": 255, "g": 255, "b": 255},
        },
        "shadow": {
            "type": "Generative",
            "generative": {
                "light_source": {"size": 0.3, "position": {"x": 0, "y": -0.5, "z": 1}},
            },
        },
        "margin": {"all": "10%", "bottom": "40px"},
    }


def test_each_image_tool_calls_its_endpoint(api: FakeApi) -> None:
    client = api.client()
    mask = "https://example.com/mask.png"

    def last() -> tuple[str, Any]:
        return api.requests[-1].path, api.requests[-1].json

    client.remove_background(IMAGE, shadow=True, crop=True, margin=Margins(top="5%"))
    assert last() == (
        "/v1/remove-background",
        {
            "image_url": IMAGE,
            "format": "png",
            "shadow": {"enabled": True},
            "crop": True,
            "margin_top": "5%",
        },
    )
    client.upscale(IMAGE)
    assert last() == ("/v1/upscale", {"image_url": IMAGE, "scale": 2})
    client.outpaint(IMAGE, left=100, format="png")
    assert last() == (
        "/v1/outpaint",
        {
            "image_url": IMAGE,
            "left": 100,
            "right": 0,
            "top": 0,
            "bottom": 0,
            "output_format": "png",
        },
    )
    client.inpaint(IMAGE, mask)
    assert last() == ("/v1/inpaint", {"image_url": IMAGE, "mask_url": mask})
    client.generate_background(IMAGE, "a beach", negative_prompt="people")
    assert last() == (
        "/v1/generate-background",
        {"image_url": IMAGE, "prompt": "a beach", "negative_prompt": "people"},
    )
    client.try_on(IMAGE, "https://example.com/shirt.jpg", remove_background=True)
    assert last() == (
        "/v1/try-on",
        {
            "person_image_url": IMAGE,
            "garment_image_url": "https://example.com/shirt.jpg",
            "preprocess_garment": "true",
            "remove_background": "true",
        },
    )


def test_a_url_and_a_file_can_be_mixed(api: FakeApi) -> None:
    api.client().inpaint(IMAGE, JPEG)
    assert api.requests[0].form["image_url"] == IMAGE
    assert api.requests[0].files["mask"] == ("image/jpeg", JPEG)


def test_results_download_without_sending_the_api_key(api: FakeApi, tmp_path: Path) -> None:
    path = tmp_path / "new" / "folder" / "out.jpg"
    api.client().upscale(IMAGE).save(path)
    assert path.read_bytes() == JPEG
    assert api.requests[-1].path == "/files/out.jpg"
    assert api.requests[-1].headers["X-API-Key"] is None


def test_api_errors_carry_the_code_and_status(api: FakeApi) -> None:
    api.reply = lambda request: (
        403,
        {"error": "Insufficient credits available", "error_code": "insufficient_api_credits"},
    )
    with pytest.raises(PixelcutError, match="Insufficient credits") as error:
        api.client().upscale(IMAGE)
    assert (error.value.code, error.value.status) == ("insufficient_api_credits", 403)
    assert len(api.requests) == 1


def test_rate_limits_are_retried_then_reported(api: FakeApi) -> None:
    api.reply = lambda request: (429, "Too Many Requests") if len(api.requests) == 1 else None
    api.client().upscale(JPEG)
    assert [request.files["image"][1] for request in api.requests] == [JPEG, JPEG]

    api.requests.clear()
    api.reply = lambda request: (429, "Too Many Requests")
    with pytest.raises(PixelcutError) as error:
        api.client(max_retries=1).upscale(IMAGE)
    assert error.value.code == "rate_limited"
    assert len(api.requests) == 2


def test_edits_are_not_repeated_after_a_server_error(api: FakeApi) -> None:
    api.reply = lambda request: (500, "oops")
    with pytest.raises(PixelcutError) as error:
        api.client().upscale(IMAGE)
    assert (error.value.code, error.value.status) == ("unexpected_response", 500)
    assert len(api.requests) == 1


def test_credits_are_a_number_and_reads_are_retried(api: FakeApi) -> None:
    api.reply = lambda request: (
        (500, "") if len(api.requests) == 1 else (200, {"credits_remaining": "42"})
    )
    assert api.client().credits() == 42
    assert len(api.requests) == 2


def test_redirects_are_refused_so_the_api_key_stays_with_the_api(api: FakeApi) -> None:
    api.reply = lambda request: (307, "")
    with pytest.raises(PixelcutError) as error:
        api.client().upscale(IMAGE)
    assert error.value.status == 307
    assert len(api.requests) == 1


def test_an_unreachable_api_is_reported() -> None:
    with pytest.raises(PixelcutError) as error:
        Pixelcut("test-key", base_url="http://127.0.0.1:9").upscale(IMAGE)
    assert error.value.code == "connection_error"


def test_videos_are_waited_for(api: FakeApi) -> None:
    replies = [
        (202, {"job_id": "job-1", "status": "pending"}),
        (200, {"job_id": "job-1", "status": "running"}),
        (200, {"status": "completed", "result_url": "https://example.com/out.mp4"}),
    ]
    api.reply = lambda request: replies[len(api.requests) - 1]
    result = api.client().loop_video(IMAGE, duration=5, audio=False)
    assert result.url == "https://example.com/out.mp4"
    assert api.requests[0].json == {"image_url": IMAGE, "duration": 5, "include_audio": False}
    assert api.requests[1].path == "/v1/video/loop/job/job-1"


def test_video_failures_and_timeouts_keep_the_job_id(api: FakeApi) -> None:
    api.reply = lambda request: (
        (202, {"job_id": "job-1"})
        if request.method == "POST"
        else (200, {"status": "failed", "error": {"message": "Too dark"}})
    )
    with pytest.raises(PixelcutError, match="Too dark") as error:
        api.client().remove_video_background("https://example.com/in.mp4", background="transparent")
    assert (error.value.code, error.value.job_id) == ("job_failed", "job-1")
    assert api.requests[0].json == {
        "video_url": "https://example.com/in.mp4",
        "background_color": "transparent",
    }

    api.reply = lambda request: (200, {"status": "running"})
    with pytest.raises(PixelcutError) as error:
        api.client().wait_for_video("loop", "job-2", timeout=0.05)
    assert (error.value.code, error.value.job_id) == ("timeout", "job-2")


def test_an_error_while_waiting_for_a_video_keeps_the_job_id(api: FakeApi) -> None:
    api.reply = lambda request: (
        (202, {"job_id": "job-1"}) if request.method == "POST" else (503, "")
    )
    with pytest.raises(PixelcutError) as error:
        api.client(max_retries=0).loop_video(IMAGE)
    assert (error.value.status, error.value.job_id) == (503, "job-1")


def test_video_backgrounds_take_the_same_colors_as_photos(api: FakeApi) -> None:
    api.reply = lambda request: (
        200,
        {"job_id": "job-1", "status": "completed", "result_url": "https://x.test/a"},
    )
    api.client().remove_video_background("https://example.com/in.mp4", background="f0a")
    assert api.requests[0].json["background_color"] == "#ff00aa"


def test_accounts_billed_by_invoice_have_no_balance(api: FakeApi) -> None:
    api.reply = lambda request: (200, {"credits_consumed": 12})
    assert api.client().credits() is None


def test_a_bad_color_fails_before_any_request(api: FakeApi) -> None:
    with pytest.raises(PixelcutError, match="hex color"):
        api.client().product_photo(IMAGE, background="white")
    assert api.requests == []
