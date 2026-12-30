"""
The photo collage shown on the homepage and the conference pages.

Photos come from the GalleryImage model, so one upload in the admin updates
every page that shows the collage.
"""
from .models import GalleryImage

COLLAGE_SIZE = 20
BLOCK_SIZE = 10

# Each block of ten tiles fills a complete rectangle. The letters are the
# grid areas laid out in templates/gallery/_assets.html.
LARGE, TALL, WIDE = 'a', 'bd', 'cgi'
ALL_TILES = 'abcdefghij'


def gallery_collage():
    """
    Collage for the first COLLAGE_SIZE active photos, or None if there are none.

    ``blocks`` holds complete blocks of ten tiles. With fewer than ten photos it
    is empty and ``images`` is shown as simple rows instead.
    """
    active = GalleryImage.objects.filter(is_active=True)
    images = list(active[:COLLAGE_SIZE])
    if not images:
        return None

    block_count = len(images) // BLOCK_SIZE
    return {
        'blocks': _arrange(images[:block_count * BLOCK_SIZE], block_count),
        'images': images,
        'total': active.count(),
    }


def _arrange(images, block_count):
    """Match portrait photos to tall tiles and panoramas to wide ones."""
    if not block_count:
        return []

    remaining = list(images)
    tiles = [{} for _ in range(block_count)]

    # The first photos lead: each opens a block in its largest tile.
    for block in tiles:
        lead = next((i for i in remaining if 1.2 <= i.aspect_ratio <= 1.8), remaining[0])
        remaining.remove(lead)
        block[LARGE] = lead

    def fill(areas, wanted):
        for area in areas:
            for block in tiles:
                photo = wanted(remaining, key=lambda i: i.aspect_ratio)
                remaining.remove(photo)
                block[area] = photo

    fill(TALL, min)
    fill(WIDE, max)

    for block in tiles:
        for area in ALL_TILES:
            if area not in block:
                block[area] = remaining.pop(0)

    return [[(area, block[area]) for area in ALL_TILES] for block in tiles]
