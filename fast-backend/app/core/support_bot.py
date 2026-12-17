"""Direct port of backend/apps/core/support_bot.py."""
import re
import unicodedata


def automated_support_reply(message: str) -> str:
    """Return an immediate, safe help-desk reply for common website questions."""
    text = unicodedata.normalize("NFKC", message).casefold()
    words = set(re.findall(r"[a-z0-9]+", text))

    if words & {"hi", "hii", "hiii", "hello", "helo", "hey", "namaste"} or "नमस्ते" in text:
        return (
            "Hello! I’m Oshitech’s automated assistant and can help right away. "
            "Tell me whether your question is about login, registration, fees, or exams."
        )

    if words & {"login", "signin", "sign", "password", "forgot", "account", "credential"}:
        return (
            "For sign-in help, choose the portal that matches your role and use the email "
            "given by your school. Use “Forgot password?” to reset it. Student accounts "
            "must use Student Login; pending registrations need school approval first. "
            "Never send your password or verification code in chat."
        )

    if words & {"admission", "admissions", "register", "registration", "pending", "approval", "approve"}:
        return (
            "Student applications are reviewed by the school administrator. After approval, "
            "the school assigns a classroom and activates the profile. You can then sign in "
            "through Student Login. Keep your application reference for follow-up."
        )

    if "code" in words or "schoolcode" in words or {"find", "school"} <= words:
        return (
            "Check the school code with your school office and enter it exactly as provided. "
            "If the school still cannot be found, send the school name and code here; a "
            "support teammate can review it."
        )

    if words & {"fee", "fees", "payment", "paid", "invoice", "receipt", "refund"}:
        return (
            "For school fees or payment status, open the Fees section in your portal and "
            "check the invoice. If it still looks wrong, send the invoice title and payment "
            "date here. Do not share card details or banking passwords."
        )

    if words & {"exam", "examination", "admit", "card", "result", "marks", "timetable"}:
        return (
            "Exam schedules, admit cards, and published results appear in the relevant "
            "section of your portal. If an item is missing, tell us your role, class, and "
            "exam name so the school team can check it."
        )

    if words & {"teacher", "staff", "classroom", "placement"}:
        return (
            "Teacher accounts need school approval and teaching assignments before access "
            "is enabled. Students need approval, classroom placement, and profile activation. "
            "Your school administrator can check the current status."
        )

    return (
        "I’m Oshitech’s automated assistant. I’ve received your message. Please include the "
        "portal, page, and what you were trying to do; a support teammate can follow up "
        "in this chat. Please don’t send passwords, OTPs, or full payment details."
    )
