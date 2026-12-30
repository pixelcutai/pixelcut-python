# Pixelcut for Python

[![PyPI version](https://img.shields.io/pypi/v/pixelcut-ai)](https://pypi.org/project/pixelcut-ai/) [![Tests](https://github.com/pixelcutai/pixelcut-python/actions/workflows/test.yml/badge.svg)](https://github.com/pixelcutai/pixelcut-python/actions/workflows/test.yml) [![MIT License](https://img.shields.io/pypi/l/pixelcut-ai)](https://github.com/pixelcutai/pixelcut-python/blob/main/LICENSE)

The official Python library for the [Pixelcut API](https://www.pixelcut.ai/api). Make product photos, remove image and video backgrounds, upscale images, and more, with one call each.

![A photo of an armchair in a living room, and the same armchair centered on white with a soft shadow](https://github.com/pixelcutai/pixelcut-python/raw/main/assets/product-photo.jpg)

- **One call per job.** Pass a file path, URL, bytes or open file and save the result.
- **Light.** The only direct dependency is `httpx`. Needs Python 3.10 or later.
- **Typed.** Every option is documented in your editor.

Using Node.js, or want a command line tool? See [pixelcut-node](https://github.com/pixelcutai/pixelcut-node).

## Get started

1. Install the package. It is called `pixelcut-ai`, and you import it as `pixelcut_ai`:

   ```bash
   pip install pixelcut-ai
   ```

2. [Get an API key](https://www.pixelcut.ai/developer-settings) and set it as `PIXELCUT_API_KEY`:

   ```bash
   export PIXELCUT_API_KEY="your-key"
   ```

3. Make a product photo:

   ```python
   from pixelcut_ai import Pixelcut

   pixelcut = Pixelcut()

   photo = pixelcut.product_photo("https://cdn3.pixelcut.app/product.jpg", size=2000)
   photo.save("listing.jpg")
   ```

Keep your API key on a server. Don't put it in code you give to other people.

## Examples

### Make a product photo

Removes the background, centers the product and adds even margins, so every listing in a catalog lines up.

```python
photo = pixelcut.product_photo(
    "mug.jpg",
    size=(1600, 2000),
    background="#f5f5f5",
    margin="10%",
    shadow="natural",
)
photo.save("mug-listing.jpg")
```

`background` also takes `"transparent"` or an image, such as `BackgroundImage(url="https://example.com/studio.jpg")`. Add your logo with `watermark=Watermark(url="https://example.com/logo.png")`.

### Remove the background from an image

```python
cutout = pixelcut.remove_background("portrait.jpg")
cutout.save("cutout.png")
```

### Upscale an image

```python
large = pixelcut.upscale("photo.jpg", scale=4)
large.save("photo-4x.jpg")
```

### Process a folder of photos

```python
from pathlib import Path

for path in Path("photos").glob("*.jpg"):
    photo = pixelcut.product_photo(path, size=2000, format="jpeg")
    photo.save(Path("listings") / path.name)
```

### Extend, retouch and restyle

```python
# Add 500 pixels to each side
pixelcut.outpaint("photo.jpg", left=500, right=500)

# Remove whatever is white on the mask
pixelcut.inpaint("photo.jpg", "mask.png")

# Put the product in a new scene
pixelcut.generate_background("mug.jpg", "on a wooden table in morning light")

# Show a garment on a person
pixelcut.try_on("person.jpg", "jacket.jpg")
```

### Make videos

These wait until the video is ready.

```python
# Turn a photo into a looping video
loop = pixelcut.loop_video("mug.jpg", motion="spin")
loop.save("mug.mp4")

# Remove a video's background. The video must be at a public URL.
clip = pixelcut.remove_video_background(
    "https://example.com/clip.mp4",
    background="transparent",
    format="webm_vp9",
)
clip.save("clip.webm")
```

### Work with Pillow

```python
import io
from PIL import Image

image = Image.open(io.BytesIO(pixelcut.remove_background("portrait.jpg").read()))
```

## Results

Every tool returns a result with:

- `save(path)`: download to a file
- `read()`: download into memory
- `url`: a temporary link

Check your balance with `pixelcut.credits()`. It is `None` if you are billed by invoice.

## Use with AI agents

Agents that write Python, such as Claude Code, Codex and Cursor, can install `pixelcut-ai` and call it directly. The machine needs `PIXELCUT_API_KEY` and network access to `*.pixelcut.ai` and to the host in the result `url`.

Agents that run shell commands can use `npx pixelcut` from [pixelcut-node](https://github.com/pixelcutai/pixelcut-node).

For chat assistants, use the [Pixelcut MCP server](https://www.pixelcut.ai/mcp) at `https://mcp.pixelcut.ai/mcp`. It signs in with a Pixelcut account instead of an API key.

## Errors

Failed calls raise a `PixelcutError` with a `code`, and the HTTP `status` if there was a response.

```python
from pixelcut_ai import PixelcutError

try:
    pixelcut.upscale("photo.jpg")
except PixelcutError as error:
    if error.code == "insufficient_api_credits":
        print("Top up at https://www.pixelcut.ai/developer-settings")
    raise
```

Rate-limited calls are retried for you. Edits that fail for any other reason are not, because a retry could be charged twice.

If a video takes longer than 15 minutes, the error has a `job_id`. Any other error while waiting has one too. Carry on waiting with `pixelcut.wait_for_video("loop", error.job_id)`.

## Credits

Each call uses API credits from your Pixelcut account. Eligible new accounts get 50 free credits, and [monthly plans](https://www.pixelcut.ai/docs/developer-guide/getting-started/pricing) start at 1,000 credits for $10.

| Tool | Credits |
| --- | --- |
| Product photo | 5 |
| Background removal | 2, or 5 with an AI shadow |
| Upscale | 2 at 2x, 4 at 4x |
| Outpaint | 5 |
| Inpaint | 3 fast, 5 generative |
| Generate background | 4 |
| Virtual try-on | 10 |
| Video background removal | 1 per 30 frames |
| Looping video | 4, 8 or 16 per second at 480p, 768p or 1080p |

## Limits

| Tool | Image types | Largest image |
| --- | --- | --- |
| Product photo, background removal | JPEG, PNG, WebP, HEIC, HEIF, AVIF | 50 MiB, 10,000 pixels per side |
| Inpaint | JPEG, PNG | 25 MiB, 4,096 pixels per side |
| Other image tools | JPEG, PNG | 25 MiB, 6,000 pixels per side |

- Result links stop working after 24 hours, so save the files you want to keep.

## Links

- [`pixelcut-ai` on PyPI](https://pypi.org/project/pixelcut-ai/)
- [API documentation](https://www.pixelcut.ai/docs) and [OpenAPI spec](https://www.pixelcut.ai/openapi.json)
- [Pixelcut for Node.js](https://github.com/pixelcutai/pixelcut-node), or [`pixelcut` on npm](https://www.npmjs.com/package/pixelcut)
- [Pixelcut for ComfyUI](https://github.com/pixelcutai/comfyui-pixelcut)
- [Report a bug](https://github.com/pixelcutai/pixelcut-python/issues), or email [api@pixelcut.ai](mailto:api@pixelcut.ai)

Released under the [MIT License](https://github.com/pixelcutai/pixelcut-python/blob/main/LICENSE). Use of the API is covered by the [API terms](https://www.pixelcut.ai/api-terms).
