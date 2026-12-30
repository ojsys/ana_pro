import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .gallery import ALL_TILES, gallery_collage
from .models import GalleryImage


def photo(name='photo.jpg', size=(60, 40), orientation=None):
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    buffer = BytesIO()
    Image.new('RGB', size, 'green').save(buffer, 'JPEG', exif=exif)
    return SimpleUploadedFile(name, buffer.getvalue(), 'image/jpeg')


class GalleryTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

    def add(self, count, **kwargs):
        return [GalleryImage.objects.create(title=f'Photo {i}', order=i, image=photo(f'p{i}.jpg'), **kwargs)
                for i in range(count)]

    def test_large_rotated_upload_is_resized_upright_with_thumbnail(self):
        image = GalleryImage.objects.create(title='Big', image=photo(size=(3000, 1500), orientation=6))
        image.refresh_from_db()
        self.assertEqual((image.width, image.height), (1000, 2000))
        with Image.open(image.image) as saved, Image.open(image.thumbnail) as thumb:
            self.assertEqual(saved.size, (1000, 2000))
            self.assertEqual(thumb.size, (450, 900))

    def test_editing_a_caption_keeps_the_files(self):
        image = self.add(1)[0]
        before = (image.image.name, image.thumbnail.name)
        image = GalleryImage.objects.get()
        image.title = 'New caption'
        image.save()
        image.refresh_from_db()
        self.assertEqual((image.image.name, image.thumbnail.name), before)

    def test_collage_uses_the_first_twenty_photos_once_each(self):
        images = self.add(23)
        gallery = gallery_collage()
        self.assertEqual(gallery['total'], 23)
        self.assertEqual([''.join(a for a, _ in b) for b in gallery['blocks']], [ALL_TILES] * 2)
        shown = [p.pk for block in gallery['blocks'] for _, p in block]
        self.assertCountEqual(shown, [i.pk for i in images[:20]])

    def test_small_and_empty_galleries(self):
        self.assertIsNone(gallery_collage())
        self.add(4)
        gallery = gallery_collage()
        self.assertEqual((gallery['blocks'], len(gallery['images'])), ([], 4))

    def test_one_upload_appears_on_every_gallery_page(self):
        from conference.models import Conference
        Conference.objects.create(theme='T', start_date='2026-10-27', end_date='2026-10-28',
                                  venue='V', description='D')
        image = self.add(1)[0]
        hidden = GalleryImage.objects.create(title='Hidden', image=photo('hidden.jpg'), is_active=False)
        for name in ('website:home', 'website:gallery', 'conference:landing', 'conference:report'):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertContains(response, image.image.url)
                self.assertNotContains(response, hidden.image.url)

    def test_pages_work_without_photos_or_conference(self):
        for name in ('website:home', 'website:gallery', 'conference:landing', 'conference:report'):
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
