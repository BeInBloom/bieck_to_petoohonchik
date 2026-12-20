import warnings
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.services.ad_exceptions import InvalidAdImageError
from app.services.models import AdImageUpload

MAX_AD_IMAGES = 10
MAX_AD_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
MAX_AD_IMAGE_PIXELS = 40_000_000

_IMAGE_CONTENT_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


def validate_image(upload: AdImageUpload) -> str:
    if not upload.content:
        raise InvalidAdImageError("image must not be empty")
    if len(upload.content) > MAX_AD_IMAGE_SIZE_BYTES:
        raise InvalidAdImageError("image exceeds 5 MiB")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(upload.content)) as image:
                detected_type = _IMAGE_CONTENT_TYPES.get(image.format or "")
                if detected_type is None:
                    raise InvalidAdImageError("image must be JPEG, PNG or WebP")
                _validate_image_dimensions(image)
                # Pillow's verify checks PNG chunk integrity and closes the stream.
                if image.format == "PNG":
                    image.verify()
                    with Image.open(BytesIO(upload.content)) as png:
                        png.load()
                else:
                    image.load()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
    ) as error:
        raise InvalidAdImageError("image is corrupt or cannot be decoded") from error

    if upload.content_type != detected_type:
        raise InvalidAdImageError("image Content-Type does not match its contents")
    return detected_type


def _validate_image_dimensions(image: Image.Image) -> None:
    if image.width <= 0 or image.height <= 0:
        raise InvalidAdImageError("image dimensions must be positive")
    if image.width * image.height > MAX_AD_IMAGE_PIXELS:
        raise InvalidAdImageError("image exceeds 40 megapixels")
