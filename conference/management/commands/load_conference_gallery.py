"""
Add the October 2026 conference photos to the site gallery.
Run on the server: python manage.py load_conference_gallery --settings=akilimo_nigeria.settings.production

Safe to run again: photos already in the gallery are left as they are, including
any caption, order or visibility changes made in the admin.
"""
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from website.models import GalleryImage

PHOTO_DIR = Path(__file__).resolve().parents[2] / 'static' / 'conference' / 'report-2026'

# In display order; the first 20 make up the collage. Two files in PHOTO_DIR are
# left out because they are tighter crops of photos listed here:
# partnership-marketplace.jpg and pitching-the-deals.jpg.
PHOTOS = [
    ('conference-delegates', 'opening', 'Delegates at the first AKILIMO International Conference in Lagos.'),
    ('innovation-exhibitors', 'innovation', 'Exhibitors at the conference innovation display.'),
    ('plenary-delegate', 'sessions', 'A delegate follows the plenary discussions on innovation and farmer services.'),
    ('akilimo-chatbot-presentation', 'innovation', 'Presentation showcasing the AKILIMO AI chatbot.'),
    ('recognition-ceremony', 'awards', 'An award presentation during the conference recognition ceremony.'),
    ('networking-energiser', 'networking', 'Participants interact during a networking and energiser session.'),
    ('day-one-speaker', 'sessions', 'A speaker addresses delegates during Day 1.'),
    ('drone-innovation', 'innovation', 'Participants beside an agricultural drone display.'),
    ('partnership-working-group', 'partnership', 'A working group develops partnership opportunities during the Marketplace.'),
    ('business-networking', 'networking', 'Delegates exchange views during business networking.'),
    ('day-two-panel', 'sessions', 'Panellists take part in the Day 2 industry and partnership programme.'),
    ('day-two-speaker', 'sessions', 'A speaker addresses the conference on Day 2.'),
    ('research-dialogue', 'sessions', 'A participant contributes to the research presentation discussion.'),
    ('award-plaques', 'awards', 'Award plaques presented at the conference.'),
    ('johnvents-award', 'awards', 'Presentation of an award to the Johnvents CEO following his presentation.'),
    ('conference-backdrop', 'opening', 'The conference backdrop displays the theme and event details.'),
    ('registration-centre', 'opening', 'Participants collect conference materials at the registration centre.'),
    ('local-organising-committee', 'networking', 'Members of the Local Organising Committee.'),
    ('country-associations', 'networking', 'General Secretaries of the AKILIMO Nigeria, Ghana and Tanzania associations.'),
    ('akilimo-team', 'opening', 'Members of the AKILIMO team at the conference.'),
    ('ghana-country-engagement', 'networking', 'Delegates from the AKILIMO Ghana Association during country engagement.'),
    ('opening-proceedings', 'opening', 'Delegates follow the opening proceedings.'),
    ('tanzania-country-presentation', 'sessions', 'The AKILIMO Tanzania General Secretary presents country scaling experience.'),
    ('industry-executive-plenary', 'sessions', 'The Industry Table executive plenary.'),
    ('stakeholder-exchange', 'networking', 'Stakeholders from different institutions exchange views.'),
    ('compiling-discussion-outcomes', 'partnership', 'Partners compare notes and compile discussion outcomes.'),
    ('conference-greetings', 'networking', 'Delegates exchange greetings beside the conference display.'),
    ('day-one-recap', 'sessions', 'A facilitator presents the highlights of Day 1.'),
    ('rotating-table-discussions', 'partnership', 'Participants consider rotating table discussions.'),
    ('between-session-conversations', 'networking', 'Participants continue conversations between sessions.'),
    ('rotating-discussions', 'partnership', 'Delegates exchange views during the rotating discussions.'),
    ('opening-delegates', 'opening', 'Delegates listen and participate in the opening proceedings.'),
    ('conference-discussions', 'networking', 'Participants engage in conference discussions.'),
    ('facilitated-discussion', 'partnership', 'A participant contributes to a facilitated table discussion.'),
    ('conference-presentations', 'sessions', 'Participants listen to presentations from their conference table.'),
]


class Command(BaseCommand):
    help = 'Adds the October 2026 conference photos to the site gallery'

    def handle(self, *args, **options):
        added = 0
        for position, (stem, category, caption) in enumerate(PHOTOS, start=1):
            name = f'conference-2026-{stem}'
            if GalleryImage.objects.filter(image__startswith=f'gallery/{name}').exists():
                continue
            with open(PHOTO_DIR / f'{stem}.jpg', 'rb') as photo:
                GalleryImage.objects.create(
                    title=caption.rstrip('.'),
                    category=category,
                    order=position * 10,
                    image=File(photo, name=f'{name}.jpg'),
                )
            added += 1
        self.stdout.write(self.style.SUCCESS(
            f'Added {added} photos; {len(PHOTOS) - added} were already in the gallery.'))
