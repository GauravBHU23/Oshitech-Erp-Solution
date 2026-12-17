import unittest
import uuid
from unittest.mock import AsyncMock, MagicMock

from app.academics.models import Course
from app.core.crud_base import validate_related_objects
from app.core.errors import ApiError


class RelatedObjectTenantValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_related_lookup_is_constrained_to_the_target_school(self):
        school_id = uuid.uuid4()
        course_id = uuid.uuid4()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = course_id
        db.execute.return_value = result

        await validate_related_objects(
            db,
            school_id,
            {"course_id": course_id},
            {"course_id": Course},
        )

        statement = db.execute.await_args.args[0]
        parameters = statement.compile().params.values()
        self.assertIn(school_id, parameters)
        self.assertIn(course_id, parameters)

    async def test_rejects_related_object_not_found_in_target_school(self):
        school_id = uuid.uuid4()
        course_id = uuid.uuid4()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        db.execute.return_value = result

        with self.assertRaises(ApiError) as raised:
            await validate_related_objects(
                db,
                school_id,
                {"course_id": course_id},
                {"course_id": Course},
            )

        self.assertEqual(raised.exception.status_code, 400)
        self.assertIn("course", raised.exception.errors)
