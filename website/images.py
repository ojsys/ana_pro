"""Preparing uploaded photos: phone and camera originals are far larger than any screen needs."""
import os
from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_SIZE = (2000, 2000)


def prepare_photo(upload):
    """
    Cap the size and apply the camera's rotation.

    Returns the file to store and the opened picture. The file is the upload
    itself when nothing needed changing.
    """
    upload.open()
    original = Image.open(upload)
    # iPhones produce MPO files, which are JPEGs with extra frames.
    image_format = 'JPEG' if original.format in (None, 'MPO') else original.format
    rotated = original.getexif().get(0x0112, 1) != 1
    picture = ImageOps.exif_transpose(original)

    if rotated or picture.width > MAX_SIZE[0] or picture.height > MAX_SIZE[1]:
        picture.thumbnail(MAX_SIZE, Image.Resampling.LANCZOS)
        buffer = BytesIO()
        picture.save(buffer, format=image_format, quality=88)
        return ContentFile(buffer.getvalue(), name=os.path.basename(upload.name)), picture

    picture.load()
    upload.seek(0)
    return upload, picture
