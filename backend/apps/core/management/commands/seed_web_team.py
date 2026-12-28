"""Add the founding developer to the Web Team page (safe to run again — skips if already present)."""
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from apps.core.models import WebTeamMember

PHOTO = Path(__file__).resolve().parents[2] / "assets" / "web-team-gaurav-kumar.jpg"


class Command(BaseCommand):
    help = "Seed the Web Team page with Gaurav Kumar (developer & maintainer)."

    def handle(self, *args, **options):
        email = "gaurav.saf.civ26@itbhu.ac.in"
        if WebTeamMember.objects.filter(email=email).exists():
            self.stdout.write("Already present.")
            return
        member = WebTeamMember(
            name="Gaurav Kumar",
            role="Developer & Maintainer",
            group=WebTeamMember.Group.LEAD,
            organization="MCA, Banaras Hindu University · Project Assistant, IIT (BHU) Varanasi",
            skills="Full-Stack Development, Next.js, Django, FastAPI, Blockchain DApps, GIS.",
            email=email,
            linkedin_url="https://www.linkedin.com/in/gaurav-kumar-104264296/",
            github_url="https://github.com/GauravBHU23",
            portfolio_url="https://gaurav-kumar-portfolio-three.vercel.app/",
            display_order=0,
        )
        with PHOTO.open("rb") as handle:
            member.photo.save("gaurav-kumar.jpg", File(handle), save=False)
        member.save()
        self.stdout.write(self.style.SUCCESS(f"Added {member.name}."))
