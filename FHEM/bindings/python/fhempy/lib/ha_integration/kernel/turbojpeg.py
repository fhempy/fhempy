"""Stand-in for PyTurboJPEG: it needs numpy and a library of the system. The
cameras of Home Assistant only make pictures smaller with it, Pillow can too.
"""

import io


class TurboJPEG:
    """What homeassistant/components/camera/img_util.py uses."""

    def decode_header(self, data):
        """width, height, subsampling and colorspace, the last two are unused"""
        from PIL import Image

        with Image.open(io.BytesIO(data)) as image:
            return (*image.size, 0, 0)

    def scale_with_quality(self, data, scaling_factor=(1, 1), quality=85, flags=0):
        from PIL import Image

        with Image.open(io.BytesIO(data)) as image:
            size = [
                max(1, side * scaling_factor[0] // scaling_factor[1])
                for side in image.size
            ]
            # skips details right when the picture is decoded
            image.draft("RGB", size)
            small = image.convert("RGB").resize(size)
        out = io.BytesIO()
        small.save(out, "JPEG", quality=quality)
        return out.getvalue()
