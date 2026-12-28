import os
from django.core.asgi import get_asgi_application
from django.db import connection
from django.urls import resolve

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
application = get_asgi_application()

# Each Windows Uvicorn worker imports this entry point after spawning.
# Wait for its first connection before accepting HTTP traffic.
if connection.settings_dict.get("OPTIONS", {}).get("pool"):
    connection.pool.open()
    connection.pool.wait(timeout=90)
    # Load the URL tree during worker startup instead of on a visitor's request.
    resolve("/api/ready/")
