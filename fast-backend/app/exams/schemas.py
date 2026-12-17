"""Matches apps/exams/serializers.py's field sets and cross-field validators."""
import uuid
from datetime import date as date_type
from datetime import time as time_type
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    name: str
    course: uuid.UUID = Field(validation_alias="course_id")
    academic_year: uuid.UUID = Field(validation_alias="academic_year_id")
    start_date: date_type
    end_date: date_type
    status: str
    results_published: bool
    results_locked: bool


class ExamCreate(BaseModel):
    name: str = Field(max_length=200)
    course: uuid.UUID
    academic_year: uuid.UUID
    start_date: date_type
    end_date: date_type
    status: str = "draft"
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_date_order(self):
        if self.end_date < self.start_date:
            raise ValueError("The end date must be on or after the start date.")
        return self


class ExamUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    course: uuid.UUID | None = None
    academic_year: uuid.UUID | None = None
    start_date: date_type | None = None
    end_date: date_type | None = None
    status: str | None = None


class ExamScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    exam: uuid.UUID = Field(validation_alias="exam_id")
    subject: uuid.UUID = Field(validation_alias="subject_id")
    date: date_type
    start_time: time_type
    end_time: time_type
    max_marks: int
    pass_marks: int
    venue: str


class ExamScheduleCreate(BaseModel):
    exam: uuid.UUID
    subject: uuid.UUID
    date: date_type
    start_time: time_type
    end_time: time_type
    max_marks: int = 100
    pass_marks: int = 33
    venue: str = Field(default="", max_length=100)
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_marks_and_times(self):
        if self.pass_marks > self.max_marks:
            raise ValueError("Pass marks cannot exceed maximum marks.")
        if self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time.")
        return self


class ExamScheduleUpdate(BaseModel):
    exam: uuid.UUID | None = None
    subject: uuid.UUID | None = None
    date: date_type | None = None
    start_time: time_type | None = None
    end_time: time_type | None = None
    max_marks: int | None = None
    pass_marks: int | None = None
    venue: str | None = Field(default=None, max_length=100)


class AdmitCardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    exam: uuid.UUID = Field(validation_alias="exam_id")
    exam_name: str
    exam_start_date: date_type
    exam_end_date: date_type
    course_name: str
    academic_year_name: str
    school_name: str
    school_code: str
    school_address: str
    school_city: str
    school_state: str
    school_phone: str
    student: uuid.UUID = Field(validation_alias="student_id")
    student_name: str
    student_photo: str | None
    admission_no: str
    roll_no: str
    class_level: str
    father_name: str
    mother_name: str
    date_of_birth: date_type | None
    code: str
    is_revoked: bool


class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    exam: uuid.UUID = Field(validation_alias="exam_id")
    exam_name: str
    student: uuid.UUID = Field(validation_alias="student_id")
    student_name: str
    admission_no: str
    roll_no: str
    subject: uuid.UUID = Field(validation_alias="subject_id")
    subject_name: str
    max_marks: int | None
    pass_marks: int | None
    marks_obtained: Decimal | None
    is_absent: bool
    remarks: str


class ResultCreate(BaseModel):
    exam: uuid.UUID
    student: uuid.UUID
    subject: uuid.UUID
    marks_obtained: Decimal | None = None
    is_absent: bool = False
    remarks: str = Field(default="", max_length=200)
    school: uuid.UUID | None = None


class ResultUpdate(BaseModel):
    """exam/student/subject are immutable after creation (matches ResultSerializer's
    validate()); only marks/absence/remarks can change."""
    marks_obtained: Decimal | None = None
    is_absent: bool | None = None
    remarks: str | None = Field(default=None, max_length=200)


class BulkResultEntryIn(BaseModel):
    student: uuid.UUID
    marks_obtained: Decimal | None = None
    is_absent: bool = False
    remarks: str = Field(default="", max_length=200)


class BulkResultIn(BaseModel):
    exam: uuid.UUID
    subject: uuid.UUID
    entries: list[BulkResultEntryIn] = Field(min_length=1)


class AdmitCardVerifyOut(BaseModel):
    valid: bool
    exam: str | None = None
    school: str | None = None
