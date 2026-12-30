from django.contrib import admin

from .models import (
    StreExam,
    StreExamAnswer,
    StreExamSession,
    StreQuestion,
    StreQuestionOption,
    StreRegistration,
    StreSubject,
)

admin.site.register(StreExam)
admin.site.register(StreSubject)


@admin.register(StreRegistration)
class StreRegistrationAdmin(admin.ModelAdmin):
    list_display = ("registration_no", "first_name", "last_name", "email", "mobile", "status", "exam_mode", "roll_no")
    list_filter = ("status", "exam_mode", "exam")
    search_fields = ("registration_no", "email", "mobile", "first_name", "last_name")
    exclude = ("aadhaar_encrypted", "id_proof_number_encrypted")


class StreQuestionOptionInline(admin.TabularInline):
    model = StreQuestionOption
    extra = 4


@admin.register(StreQuestion)
class StreQuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "exam", "marks", "order", "is_active")
    list_filter = ("exam", "is_active")
    search_fields = ("text",)
    inlines = [StreQuestionOptionInline]


@admin.register(StreExamSession)
class StreExamSessionAdmin(admin.ModelAdmin):
    list_display = ("registration", "status", "started_at", "ends_at", "score")
    list_filter = ("status",)
    search_fields = ("registration__registration_no", "registration__email")


@admin.register(StreExamAnswer)
class StreExamAnswerAdmin(admin.ModelAdmin):
    list_display = ("session", "question", "selected_option", "answered_at")
    search_fields = ("session__registration__registration_no",)
