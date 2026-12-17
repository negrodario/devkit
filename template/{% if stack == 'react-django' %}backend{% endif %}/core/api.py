from typing import Literal

from django.db import DatabaseError, connection
from ninja import NinjaAPI, Schema, Status

api = NinjaAPI(title="Development API", version="1.0.0")


class Health(Schema):
    status: Literal["ok", "error"]
    db: bool


@api.get("/health", response={200: Health, 503: Health}, operation_id="health")
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            healthy = cursor.fetchone() == (1,)
    except DatabaseError:
        healthy = False
    return Status(
        200 if healthy else 503,
        {"status": "ok" if healthy else "error", "db": healthy},
    )
