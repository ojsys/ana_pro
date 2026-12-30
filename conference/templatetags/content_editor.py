from django import template
from django.templatetags.static import static
from django.utils.html import escape, format_html
from django.utils.safestring import mark_safe

register = template.Library()

# Photos that ship with the code (conference/static/conference/report-2026).
DEFAULT_PHOTO = 'conference/report-2026/{}.jpg'


def _per_request(context, name, load):
    """Load a lookup once per request; these pages use dozens of editable items."""
    request = context.get('request')
    if request is None:
        return load()
    if not hasattr(request, name):
        setattr(request, name, load())
    return getattr(request, name)


def _is_editor(context):
    request = context.get('request')
    user = getattr(request, 'user', None)
    return bool(user and user.is_authenticated and user.is_staff)


@register.simple_tag(takes_context=True)
def editable(context, key, default=''):
    """
    Renders stored content for `key`, or `default` if none saved yet.
    For staff users it wraps the text in a span with data-editable attributes
    so the frontend editor can make it clickable and saveable.
    """
    from conference.models import ContentBlock

    blocks = _per_request(
        context, '_content_blocks', lambda: dict(ContentBlock.objects.values_list('key', 'content')))
    content = blocks.get(key, default)

    if _is_editor(context):
        # content may include HTML; trust DB
        return mark_safe(
            f'<span class="editable-block" data-editable-key="{escape(key)}">{content}</span>')
    return mark_safe(content)


def _photo(context, name):
    """URL and custom description (None if not replaced) of the photo called `name`."""
    from conference.models import ContentImage
    from website.models import GalleryImage

    def load():
        # The gallery holds an uploaded copy of the conference photos. Using it
        # means the pages do not depend on collectstatic having been run.
        photos = {}
        prefix = 'gallery/conference-2026-'
        for image in GalleryImage.objects.filter(image__startswith=prefix):
            stem = image.image.name[len(prefix):].rsplit('.', 1)[0]
            photos[stem] = (image.image.url, None)
        for image in ContentImage.objects.all():
            photos[image.key] = (image.image.url, image.description)
        return photos

    photos = _per_request(context, '_content_photos', load)
    return photos.get(name) or (static(DEFAULT_PHOTO.format(name)), None)


@register.simple_tag(takes_context=True)
def photo_url(context, name):
    return _photo(context, name)[0]


@register.simple_tag(takes_context=True)
def editable_photo(context, name, alt='', css='', style='', lazy=True):
    """
    An <img> staff can replace from the page itself. `name` is both the key it
    is saved under and the file name of the default photo.
    """
    url, description = _photo(context, name)
    if description is not None:
        alt = description
    editor = format_html(' data-photo-key="{}"', name) if _is_editor(context) else ''
    return format_html('<img src="{}" alt="{}" class="{}" style="{}"{}{}>',
                       url, alt, css, style, mark_safe(' loading="lazy"' if lazy else ''), editor)
