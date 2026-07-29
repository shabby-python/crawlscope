from pathlib import Path

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration

SAMPLE_DIR = Path(__file__).resolve().parents[3] / "sample-data"


def _setup_project(client_committing) -> dict:
    client_committing.post(
        "/api/v1/auth/register", json={"email": "uploader@example.com", "password": "correcthorse123"}
    )
    login = client_committing.post(
        "/api/v1/auth/login", json={"email": "uploader@example.com", "password": "correcthorse123"}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    org = client_committing.post("/api/v1/organizations", json={"name": "Upload Test Org"}, headers=headers).json()
    project = client_committing.post(
        "/api/v1/projects",
        json={"organization_id": org["id"], "name": "Test Site", "domain": "example-shop.test"},
        headers=headers,
    ).json()
    return {"headers": headers, "project": project}


@pytest.fixture
def cleanup(engine):
    yield
    with engine.connect() as conn:
        for table in (
            "log_events", "parsing_jobs", "upload_files", "uploads",
            "project_settings", "projects", "organization_members", "organizations", "users",
        ):
            conn.execute(text(f"DELETE FROM {table}"))
        conn.commit()


class TestUploadWorkflow:
    def test_upload_apache_combined_and_auto_parse(self, client_committing, cleanup):
        ctx = _setup_project(client_committing)
        headers, project = ctx["headers"], ctx["project"]

        upload = client_committing.post(
            f"/api/v1/projects/{project['id']}/uploads", headers=headers
        ).json()

        with open(SAMPLE_DIR / "apache-combined.txt", "rb") as f:
            resp = client_committing.post(
                f"/api/v1/uploads/{upload['id']}/files",
                files={"file": ("apache-combined.txt", f, "text/plain")},
                headers=headers,
            )
        assert resp.status_code == 201
        upload_file = resp.json()
        assert upload_file["detected_format"] == "apache_combined"
        assert upload_file["detection_confidence"] >= 0.6

        confirm = client_committing.post(
            f"/api/v1/upload-files/{upload_file['id']}/confirm-format",
            json={"format": "apache_combined"},
            headers=headers,
        )
        assert confirm.status_code == 200
        job = confirm.json()
        # task_always_eager=True means parsing already ran synchronously by now
        assert job["status"] in ("completed", "completed_with_warnings")
        assert job["valid_rows"] > 0
        assert job["rejected_rows"] == 0

    def test_duplicate_file_upload_is_rejected(self, client_committing, cleanup):
        ctx = _setup_project(client_committing)
        headers, project = ctx["headers"], ctx["project"]
        upload = client_committing.post(f"/api/v1/projects/{project['id']}/uploads", headers=headers).json()

        with open(SAMPLE_DIR / "apache-common.log", "rb") as f:
            first = client_committing.post(
                f"/api/v1/uploads/{upload['id']}/files",
                files={"file": ("apache-common.log", f, "text/plain")},
                headers=headers,
            )
        assert first.status_code == 201

        with open(SAMPLE_DIR / "apache-common.log", "rb") as f:
            second = client_committing.post(
                f"/api/v1/uploads/{upload['id']}/files",
                files={"file": ("apache-common.log", f, "text/plain")},
                headers=headers,
            )
        assert second.status_code == 409
        assert second.json()["error"]["code"] == "DUPLICATE_FILE"

    def test_unsupported_extension_rejected(self, client_committing, cleanup):
        ctx = _setup_project(client_committing)
        headers, project = ctx["headers"], ctx["project"]
        upload = client_committing.post(f"/api/v1/projects/{project['id']}/uploads", headers=headers).json()

        resp = client_committing.post(
            f"/api/v1/uploads/{upload['id']}/files",
            files={"file": ("malware.exe", b"not a log file", "application/octet-stream")},
            headers=headers,
        )
        assert resp.status_code == 415

    def test_gzip_upload_is_parsed(self, client_committing, cleanup):
        ctx = _setup_project(client_committing)
        headers, project = ctx["headers"], ctx["project"]
        upload = client_committing.post(f"/api/v1/projects/{project['id']}/uploads", headers=headers).json()

        with open(SAMPLE_DIR / "nginx-access.log.gz", "rb") as f:
            resp = client_committing.post(
                f"/api/v1/uploads/{upload['id']}/files",
                files={"file": ("nginx-access.log.gz", f, "application/gzip")},
                headers=headers,
            )
        assert resp.status_code == 201
        upload_file = resp.json()

        confirm = client_committing.post(
            f"/api/v1/upload-files/{upload_file['id']}/confirm-format",
            json={"format": upload_file["detected_format"] or "nginx"},
            headers=headers,
        )
        assert confirm.status_code == 200
        assert confirm.json()["valid_rows"] > 0

    def test_custom_mapping_workflow(self, client_committing, cleanup):
        ctx = _setup_project(client_committing)
        headers, project = ctx["headers"], ctx["project"]
        upload = client_committing.post(f"/api/v1/projects/{project['id']}/uploads", headers=headers).json()

        with open(SAMPLE_DIR / "custom-format.txt", "rb") as f:
            resp = client_committing.post(
                f"/api/v1/uploads/{upload['id']}/files",
                files={"file": ("custom-format.txt", f, "text/plain")},
                headers=headers,
            )
        upload_file = resp.json()
        # not a built-in format, so detection should not confidently match one
        assert upload_file["detected_format"] is None

        mapping = client_committing.post(
            f"/api/v1/projects/{project['id']}/custom-mappings",
            json={
                "name": "Pipe-delimited",
                "delimiter": "|",
                "timestamp_format": "epoch",
                "field_positions": {
                    "client_ip": 0, "timestamp": 1, "http_method": 2,
                    "url": 3, "status_code": 4, "response_bytes": 5, "user_agent": 6,
                },
            },
            headers=headers,
        ).json()

        confirm = client_committing.post(
            f"/api/v1/upload-files/{upload_file['id']}/confirm-format",
            json={"custom_mapping_id": mapping["id"]},
            headers=headers,
        )
        assert confirm.status_code == 200
        assert confirm.json()["valid_rows"] > 0
