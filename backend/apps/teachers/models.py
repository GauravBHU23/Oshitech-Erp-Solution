from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.db import models

from apps.core.models import TenantModel
from apps.core.demographics import CASTE_CATEGORY_CHOICES, STATE_CHOICES


class Teacher(TenantModel):
    class Experience(models.TextChoices):
        NONE = "0", "Fresher"
        ONE_TO_FIVE = "1_5", "1 to 5 years"
        MORE_THAN_FIVE = "more_5", "More than 5 years"

    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teacher_profile")
    employee_id = models.CharField(max_length=30)
    phone = models.CharField(max_length=15, blank=True)
    qualification = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=120, blank=True)
    domain = models.CharField(max_length=160, blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    mentor_bio = models.TextField(max_length=1200, blank=True)
    is_mentor = models.BooleanField(default=False)
    mentor_order = models.PositiveSmallIntegerField(default=0)
    experience = models.CharField(max_length=10, choices=Experience.choices, blank=True, default="")
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    caste_category = models.CharField(max_length=10, choices=CASTE_CATEGORY_CHOICES, blank=True)
    state_code = models.CharField(max_length=2, choices=STATE_CHOICES, blank=True)
    is_public = models.BooleanField(default=True)
    joining_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "employee_id"], name="uniq_teacher_emp_per_school")]
        ordering = ["employee_id"]

    def __str__(self):
        return f"{self.employee_id} - {self.user.get_full_name()}"


class TeacherRating(TenantModel):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name="ratings")
    student = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="teacher_ratings"
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    feedback = models.TextField(blank=True, max_length=2000)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "teacher"], name="uniq_student_teacher_rating")
        ]
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.student_id} rated {self.teacher_id}: {self.rating}"
