import io

import numpy as np
from PIL import Image
import pytest

from model import ImageValidationError, MAX_FILE_BYTES, decode_image


def image_bytes(mode="RGB", size=(17, 23), format="PNG"):
    stream = io.BytesIO()
    Image.new(mode, size, (10, 90, 130, 255) if mode == "RGBA" else 0).save(stream, format=format)
    return stream.getvalue()


@pytest.mark.parametrize("format", ["PNG", "JPEG", "TIFF"])
def test_native_rgb_dimensions(format):
    rgb = decode_image(image_bytes(format=format))
    assert rgb.shape == (23, 17, 3) and rgb.dtype == np.uint8


def test_opaque_rgba_is_supported_but_transparency_not():
    assert decode_image(image_bytes("RGBA")).shape == (23, 17, 3)
    stream = io.BytesIO()
    Image.new("RGBA", (5, 5), (0, 0, 0, 0)).save(stream, format="PNG")
    with pytest.raises(ImageValidationError, match="transparan"):
        decode_image(stream.getvalue())


@pytest.mark.parametrize("data", [b"", b"not an image", b"\x89PNG\r\n\x1a\ncorrupt"])
def test_corrupt_image_is_not_inferred(data):
    with pytest.raises(ImageValidationError):
        decode_image(data)


def test_format_mode_byte_and_dimension_limits():
    for data in [
        image_bytes(mode="L"), image_bytes(format="BMP"),
        image_bytes(size=(4097, 1)), b"0" * (MAX_FILE_BYTES + 1),
    ]:
        with pytest.raises(ImageValidationError):
            decode_image(data)


def test_multiframe_tiff_is_rejected():
    stream = io.BytesIO()
    image = Image.new("RGB", (5, 7))
    image.save(stream, format="TIFF", save_all=True, append_images=[image])
    with pytest.raises(ImageValidationError, match="multi-frame"):
        decode_image(stream.getvalue())
