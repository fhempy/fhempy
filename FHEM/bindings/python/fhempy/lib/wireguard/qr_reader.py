"""Reads the WireGuard QR code of a photo (fhempy side), for browsers that
can't read QR codes themselves (iPhone, Firefox, desktop) or when the
browser found nothing. Used by wireguard_client and openwrt."""

import base64
import functools
import io

from .. import utils

# photo of a QR code sent by the device page (downscaled there)
MAX_QR_IMAGE = 4 * 1024 * 1024
# the libraries are installed on first use (see qr/manifest.json)
DEPENDENCIES = "wireguard/qr"


def _variants(image):
    """the photo as it is, then sharpened and smaller copies: photos of a
    screen are often a little blurred, WireGuard QR codes are dense"""
    from PIL import Image, ImageFilter, ImageOps

    gray = ImageOps.autocontrast(image.convert("L"), cutoff=1)
    yield gray
    for size in (None, 1600, 1000, 700):
        copy = gray
        if size:
            if max(gray.size) <= size:
                continue
            copy = gray.copy()
            copy.thumbnail((size, size), Image.Resampling.LANCZOS)
        yield copy.filter(ImageFilter.UnsharpMask(radius=3, percent=200, threshold=2))


def read_qr(raw):
    """text of the first QR code in an image (blocking), None if none"""
    import zxingcpp
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(raw)) as image:
        image.load()
        # photos of phones are often stored rotated (EXIF)
        image = ImageOps.exif_transpose(image)
    for variant in _variants(image):
        for denoise in (False, True):
            codes = zxingcpp.read_barcodes(
                variant,
                formats=zxingcpp.BarcodeFormat.QRCode,
                try_denoise=denoise,
            )
            for code in codes:
                if code.text:
                    return code.text
    return None


def decode_image(value):
    """bytes of a base64 image (padding optional), ValueError if invalid"""
    value = str(value or "").strip()
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), validate=True)
    except ValueError:
        raise ValueError("not an image") from None
    if not raw or len(raw) > MAX_QR_IMAGE:
        raise ValueError("the photo is empty or too big")
    return raw


async def read_wireguard_qr(value, logger):
    """("text", "") with the WireGuard configuration of a QR code photo
    (base64) or ("", "error")"""
    from ..pkg_installer import check_and_install_dependencies

    try:
        raw = decode_image(value)
    except ValueError as err:
        return "", str(err)
    await check_and_install_dependencies(DEPENDENCIES)
    try:
        text = await utils.run_blocking(functools.partial(read_qr, raw))
    except Exception as err:  # broken image or missing library
        logger.debug("QR code not readable", exc_info=True)
        return "", f"QR code not readable ({err})"
    if not text:
        return "", (
            "No QR code found in the photo. Hold the camera closer so that "
            "the QR code fills most of the picture, and keep it sharp."
        )
    if "[Interface]" not in text:
        return "", "This QR code is not a WireGuard configuration."
    return text, ""
