from unittest.mock import patch

import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health_queries_database(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": True}


def test_health_reports_database_failure(client):
    with patch("core.api.connection.cursor", side_effect=OperationalError):
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "db": False}


def test_openapi_documents_health(client):
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    operation = response.json()["paths"]["/api/health"]["get"]
    assert operation["operationId"] == "health"
    assert set(operation["responses"]) == {"200", "503"}


def test_docs_available(client):
    assert client.get("/api/docs").status_code == 200
