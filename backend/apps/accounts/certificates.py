from pathlib import Path

from django.conf import settings


def certificate_path(application_id):
    # Keep teacher documents outside the publicly served media tree.
    return Path(settings.MEDIA_ROOT).parent / "private-uploads" / "qualifications" / f"{application_id}.pdf"
