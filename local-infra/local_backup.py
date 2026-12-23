"""Write a local custom-format backup without credentials in the command line."""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project / "backend"))
from config.settings.base import DATABASES

db = DATABASES["default"]
if db["ENGINE"] != "django.db.backends.postgresql" or db["HOST"] not in ("127.0.0.1", "localhost"):
    raise RuntimeError("Only local PostgreSQL is supported")
directory = project / "runtime-logs/backups"
directory.mkdir(exist_ok=True)
registration_only = "--registration-table" in sys.argv
stre_only = "--stre-tables" in sys.argv
prefix = "registration-table" if registration_only else "stre-tables" if stre_only else "oshitech"
output = directory / datetime.now().strftime(prefix + "-%Y%m%d-%H%M%S.dump")
with output.with_suffix(".partial").open("xb") as stream:
    subprocess.run([r"C:\Program Files\PostgreSQL\17\bin\pg_dump.exe", "-w",
                    "-h", db["HOST"], "-p", str(db["PORT"] or 5432), "-U", db["USER"],
                    "-Fc", "--no-owner", "--no-privileges",
                    *(["--table=public.accounts_registrationrequest"] if registration_only else []),
                    *(["--table=public.stre_*"] if stre_only else []), db["NAME"]],
                   stdout=stream, env={**os.environ, "PGPASSWORD": db["PASSWORD"]},
                   timeout=180, check=True)
output.with_suffix(".partial").rename(output)
print("Local dump completed", output.name)
