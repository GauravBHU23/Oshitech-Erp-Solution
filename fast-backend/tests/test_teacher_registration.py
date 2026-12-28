import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.accounts import router_registration as registration


@pytest.fixture
def application(monkeypatch):
    school = SimpleNamespace(id=uuid.uuid4())
    course = SimpleNamespace(id=uuid.uuid4(), name="Class 8")
    schools, courses = Mock(), Mock()
    schools.scalar_one_or_none.return_value = school
    courses.scalars.return_value.all.return_value = [course]
    db = Mock()
    db.execute = AsyncMock(side_effect=[schools, courses])
    db.scalar = AsyncMock(return_value=None)
    db.flush = AsyncMock()
    monkeypatch.setattr(registration, "check_email_token", Mock())
    monkeypatch.setattr(registration, "log_action", AsyncMock())
    monkeypatch.setattr(registration, "hash_password", Mock(return_value="test"))
    app = FastAPI()
    app.dependency_overrides[registration.get_db_session] = lambda: db
    app.post("/register/")(registration.register)
    data = {
        "role": "teacher", "school_code": "QA", "email": "teacher@example.org",
        "email_token": "test", "password": "Strong-Test-937!", "first_name": "Asha",
        "phone": "9876543210", "gender": "F", "state_code": "9", "caste_category": "general",
        "qualification": "M.Ed", "experience": "0", "course_ids[0]": str(course.id),
        "date_of_birth": "1995-04-15", "teaching_subjects": "Physics, Chemistry",
        "teaching_medium": "English", "permanent_address": "Test Street",
    }
    with TestClient(app) as client:
        yield client, data, db


def test_teacher_application_details(application):
    client, data, db = application
    response = client.post("/register/", data=data)
    assert response.is_success, response.text
    details = db.add.call_args.args[0].details
    assert details["date_of_birth"] == data["date_of_birth"]
    assert details["teaching_subjects"] == data["teaching_subjects"]
    assert details["course_ids"] == [data["course_ids[0]"]]
    assert details["teaching_medium"] == "English"
    assert details["permanent_address"] == "Test Street"
    assert not details["previous_school"]
    assert not details["has_qualification_certificate"]


def test_teacher_certificate(application, tmp_path, monkeypatch):
    client, data, db = application
    monkeypatch.setattr(registration, "get_settings", lambda: SimpleNamespace(media_root=tmp_path / "media"))
    pdf = b"%PDF-1.4\n%%EOF"
    response = client.post("/register/", data=data, files={"qualification_certificate": ("degree.pdf", pdf)})
    assert response.is_success, response.text
    row = db.add.call_args.args[0]
    assert row.details["has_qualification_certificate"]
    assert registration.certificate_path(row.id).read_bytes() == pdf
    db.get = AsyncMock(return_value=row)
    user = SimpleNamespace(role="school_admin", school_id=row.school_id)
    app = FastAPI()
    app.get("/certificate/{registration_id}")(registration.registration_certificate)
    app.dependency_overrides[registration.get_current_user] = lambda: SimpleNamespace(user=user)
    app.dependency_overrides[registration.get_db_session] = lambda: db
    with TestClient(app) as reviewer:
        url = f"/certificate/{row.id}"
        assert reviewer.get(url).content == pdf
        user.school_id = uuid.uuid4()
        with pytest.raises(registration.ApiError) as exc:
            reviewer.get(url)
        assert exc.value.status_code == 404
        user.role, user.school_id = "teacher", row.school_id
        with pytest.raises(registration.ApiError) as exc:
            reviewer.get(url)
        assert exc.value.status_code == 403


@pytest.mark.parametrize("content", [b"not PDF", b"%PDF-" + b"x" * (3 * 1024 * 1024)], ids=["not-pdf", "oversized-pdf"])
def test_invalid_certificate(application, content):
    client, data, db = application
    with pytest.raises(registration.ApiError) as exc:
        client.post("/register/", data=data, files={"qualification_certificate": ("degree.pdf", content)})
    assert "qualification_certificate" in exc.value.errors
    db.add.assert_not_called()


@pytest.mark.parametrize("field,value", [
    ("date_of_birth", ""), ("date_of_birth", "2099-01-01"),
    ("permanent_address", " "), ("teaching_medium", ""),
    ("date_of_birth", "2023-02-29"), ("teaching_subjects", " , "),
])
def test_teacher_required_fields(application, field, value):
    client, data, db = application
    data[field] = value
    with pytest.raises(registration.ApiError) as exc:
        client.post("/register/", data=data)
    assert field in exc.value.errors
    db.add.assert_not_called()


def test_teacher_can_apply_with_course_names_only(application):
    client, data, db = application
    del data["course_ids[0]"]
    data["course_names[0]"] = "Primary (Class 1 to 5)"
    data["course_names[1]"] = "  Computer   Science "
    response = client.post("/register/", data=data)
    assert response.is_success, response.text
    details = db.add.call_args.args[0].details
    assert details["course_ids"] == []
    assert details["course_names"] == ["Primary (Class 1 to 5)", "Computer Science"]


def test_teacher_needs_at_least_one_course_or_class(application):
    client, data, db = application
    del data["course_ids[0]"]
    with pytest.raises(registration.ApiError) as exc:
        client.post("/register/", data=data)
    assert "class_levels" in exc.value.errors
    db.add.assert_not_called()


def test_teacher_can_apply_with_class_levels_only(application):
    client, data, db = application
    del data["course_ids[0]"]
    data["class_levels[0]"] = "UKG"
    data["class_levels[1]"] = "Class 1"
    response = client.post("/register/", data=data)
    assert response.is_success, response.text
    details = db.add.call_args.args[0].details
    assert details["course_ids"] == []
    assert details["class_levels"] == ["UKG", "Class 1"]


def test_teacher_registration_rejects_unknown_class_level(application):
    client, data, db = application
    del data["course_ids[0]"]
    data["class_levels[0]"] = "Class 99"
    with pytest.raises(registration.ApiError) as exc:
        client.post("/register/", data=data)
    assert "class_levels" in exc.value.errors
    db.add.assert_not_called()
