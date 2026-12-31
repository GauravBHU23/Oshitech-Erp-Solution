package `in`.oshitech.erp.core.util

/** Exact constants copied 1:1 from frontend/src/lib/stre.ts and RegistrationForm.tsx. */
object OshitechConstants {
    val GENDER_OPTIONS = listOf(
        "F" to "Female",
        "M" to "Male",
        "O" to "Other",
    )

    val CASTE_CATEGORIES = listOf(
        "general" to "General",
        "obc" to "OBC",
        "sc" to "SC",
        "st" to "ST",
        "gen_ews" to "Gen-EWS",
    )

    val EXPERIENCE_OPTIONS = listOf(
        "0" to "Fresher",
        "1_5" to "1 to 5 years",
        "more_5" to "More than 5 years",
    )

    val STUDENT_CLASSES = (1..12).map { it.toString() to "Class $it" }

    val TEACHER_CLASS_LEVELS = listOf("Nursery", "LKG", "UKG") +
        (1..12).map { "Class $it" } +
        listOf("Graduation", "Postgraduation")

    val INDIAN_STATES = listOf(
        "35" to "Andaman & Nicobar Islands",
        "28" to "Andhra Pradesh",
        "12" to "Arunachal Pradesh",
        "18" to "Assam",
        "10" to "Bihar",
        "22" to "Chhattisgarh",
        "4" to "Chandigarh",
        "7" to "NCT of Delhi",
        "30" to "Goa",
        "24" to "Gujarat",
        "2" to "Himachal Pradesh",
        "6" to "Haryana",
        "20" to "Jharkhand",
        "1" to "Jammu & Kashmir",
        "29" to "Karnataka",
        "32" to "Kerala",
        "31" to "Lakshadweep",
        "37" to "Ladakh",
        "27" to "Maharashtra",
        "17" to "Meghalaya",
        "14" to "Manipur",
        "23" to "Madhya Pradesh",
        "15" to "Mizoram",
        "13" to "Nagaland",
        "21" to "Odisha",
        "3" to "Punjab",
        "34" to "Puducherry",
        "8" to "Rajasthan",
        "11" to "Sikkim",
        "33" to "Tamil Nadu",
        "16" to "Tripura",
        "36" to "Telangana",
        "5" to "Uttarakhand",
        "9" to "Uttar Pradesh",
        "19" to "West Bengal",
    )

    // ---- STRE exact constants matching frontend/src/lib/stre.ts & backend/fast-backend ----
    val STRE_GENDERS = listOf(
        "male" to "Male",
        "female" to "Female",
        "other" to "Other",
    )

    val STRE_EXAM_MODES = listOf(
        "offline" to "Offline (exam centre)",
        "online" to "Online (through the website)",
    )

    val STRE_ID_PROOF_TYPES = listOf(
        "school_id" to "School ID Card",
        "college_id" to "College ID Card",
        "aadhaar" to "Aadhaar Number",
        "government_id" to "Other Government ID Card",
    )

    /** STRE registration starts at Class 3. */
    val STRE_REGISTRATION_LEVELS = (3..12).map { it.toString() to "Class $it" } + listOf(
        "grad" to "Graduation",
        "pg" to "Post-Graduation",
    )

    val STRE_COLLEGE_LEVELS = setOf("11", "12", "grad", "pg")

    val STRE_DEFAULT_INTERESTS = listOf(
        "Game Development", "App Development", "Web Development", "Artificial Intelligence", "Robotics",
        "Coding / Programming", "Science Experiments", "Mathematics Olympiad", "Drawing & Painting", "Music",
        "Dance", "Sports", "Reading & Writing", "Public Speaking / Debate", "Photography", "Quiz",
    )

    fun streSchoolFieldLabel(classLevel: String): String =
        if (classLevel in STRE_COLLEGE_LEVELS) "College / University Name" else "School Name"

    fun streIdProofLabel(type: String): String =
        STRE_ID_PROOF_TYPES.firstOrNull { it.first == type }?.second ?: "Identity document"
}
