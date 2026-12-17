"""Direct port of backend/apps/core/demographics.py's choice lists — used to turn
a stored code (e.g. "obc", "9") into its display label (e.g. "OBC", "Uttar Pradesh")
the same way Django's get_FOO_display() does."""

CASTE_CATEGORY_CHOICES = [
    ("general", "General"),
    ("obc", "OBC"),
    ("sc", "SC"),
    ("st", "ST"),
    ("gen_ews", "Gen-EWS"),
]

STATE_CHOICES = [
    ("35", "Andaman & Nicobar Islands"),
    ("28", "Andhra Pradesh"),
    ("12", "Arunachal Pradesh"),
    ("18", "Assam"),
    ("10", "Bihar"),
    ("22", "Chhattisgarh"),
    ("4", "Chandigarh"),
    ("7", "NCT of Delhi"),
    ("30", "Goa"),
    ("24", "Gujarat"),
    ("2", "Himachal Pradesh"),
    ("6", "Haryana"),
    ("20", "Jharkhand"),
    ("1", "Jammu & Kashmir"),
    ("29", "Karnataka"),
    ("32", "Kerala"),
    ("31", "Lakshadweep"),
    ("37", "Ladakh"),
    ("27", "Maharashtra"),
    ("17", "Meghalaya"),
    ("14", "Manipur"),
    ("23", "Madhya Pradesh"),
    ("15", "Mizoram"),
    ("13", "Nagaland"),
    ("21", "Odisha"),
    ("3", "Punjab"),
    ("34", "Puducherry"),
    ("8", "Rajasthan"),
    ("11", "Sikkim"),
    ("33", "Tamil Nadu"),
    ("16", "Tripura"),
    ("36", "Telangana"),
    ("5", "Uttarakhand"),
    ("9", "Uttar Pradesh"),
    ("19", "West Bengal"),
]

CASTE_CATEGORY_LABELS = dict(CASTE_CATEGORY_CHOICES)
STATE_LABELS = dict(STATE_CHOICES)

GENDER_LABELS = {"M": "Male", "F": "Female", "O": "Other"}
TEACHER_EXPERIENCE_LABELS = {"0": "Fresher", "1_5": "1 to 5 years", "more_5": "More than 5 years"}
