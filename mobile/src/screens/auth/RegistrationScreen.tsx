import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { NativeStackScreenProps } from "@react-navigation/native-stack";
import {
  ApiError,
  RegistrationOptions,
  fetchRegistrationOptions,
  sendRegistrationOtp,
  submitRegistration,
  verifyRegistrationOtp,
} from "../../api/client";
import { AuthStackParamList } from "../../navigation/types";
import { colors, gradients } from "../../theme/colors";

/** Classes are the same at every school, so a teacher can pick these without waiting for the school to set anything up. */
const TEACHER_CLASS_LEVELS = ["Nursery", "LKG", "UKG", ...Array.from({ length: 12 }, (_, index) => `Class ${index + 1}`)];

type Props = NativeStackScreenProps<AuthStackParamList, "Register">;

const GENDERS = [
  { value: "F", label: "Female" },
  { value: "M", label: "Male" },
  { value: "O", label: "Other" },
];

const EXPERIENCE_OPTIONS = [
  { value: "0", label: "Fresher" },
  { value: "1_5", label: "1 to 5 years" },
  { value: "more_5", label: "More than 5 years" },
];

/** Extracts the backend's {field: [messages]} / {detail: string} error shape
 * into one display string — same pattern as the website's fieldErrors(). */
function extractError(err: unknown): string {
  if (!(err instanceof ApiError)) return "Check your connection and try again.";
  const body = err.body;
  if (typeof body === "string") return body;
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === "string") return record.detail;
    const firstKey = Object.keys(record)[0];
    if (firstKey) {
      const value = record[firstKey];
      const message = Array.isArray(value) ? value[0] : value;
      if (typeof message === "string") return message;
      if (message && typeof message === "object" && "msg" in message && typeof message.msg === "string") {
        return message.msg;
      }
    }
  }
  return "Something went wrong. Please try again.";
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function RegistrationScreen({ route, navigation }: Props) {
  const role = route.params.role;
  const isStudent = role === "student";

  const [schoolCode, setSchoolCode] = useState("");
  const [options, setOptions] = useState<RegistrationOptions | null>(null);
  const [lookupBusy, setLookupBusy] = useState(false);

  const [email, setEmail] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [emailToken, setEmailToken] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpBusy, setOtpBusy] = useState(false);
  const [resendIn, setResendIn] = useState(0);
  useEffect(() => {
    if (resendIn <= 0) return;
    const timer = setTimeout(() => setResendIn((seconds) => Math.max(0, seconds - 1)), 1000);
    return () => clearTimeout(timer);
  }, [resendIn]);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [gender, setGender] = useState("");
  const [casteCategory, setCasteCategory] = useState("");
  const [stateCode, setStateCode] = useState("");

  // student-only
  const [classLevel, setClassLevel] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [fatherName, setFatherName] = useState("");
  const [motherName, setMotherName] = useState("");
  const [guardianPhone, setGuardianPhone] = useState("");
  const [address, setAddress] = useState("");
  const [courseId, setCourseId] = useState("");
  const [academicYearId, setAcademicYearId] = useState("");

  // teacher-only
  const [qualification, setQualification] = useState("");
  const [experience, setExperience] = useState("");
  const [selectedCourseIds, setSelectedCourseIds] = useState<string[]>([]);
  const [classLevels, setClassLevels] = useState<string[]>([]);
  const toggleClassLevel = (level: string) =>
    setClassLevels((current) => (current.includes(level) ? current.filter((l) => l !== level) : [...current, level]));

  const [submitBusy, setSubmitBusy] = useState(false);
  const [error, setError] = useState("");
  const [successDetail, setSuccessDetail] = useState("");
  const [otpError, setOtpError] = useState("");
  const busy = lookupBusy || otpBusy || submitBusy;
  const canSubmit = !busy && !!options && !!emailToken && true;

  const changeEmail = (text: string) => {
    setEmail(text);
    setOtpCode("");
    setOtpSent(false);
    setEmailToken("");
    setOtpError("");
    setResendIn(0);
    setError("");
  };

  const lookupSchool = async () => {
    const code = schoolCode.trim();
    if (!code) {
      setError("Enter your school code.");
      return;
    }
    setError("");
    setLookupBusy(true);
    try {
      setOptions(await fetchRegistrationOptions(code));
    } catch (err) {
      setOptions(null);
      setError(err instanceof ApiError && err.status === 404 ? "No active school found with this code. Check with your school office." : extractError(err));
    } finally {
      setLookupBusy(false);
    }
  };

  const sendOtp = async () => {
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setOtpError("Enter a valid email address.");
      return;
    }
    setOtpError("");
    setError("");
    setOtpBusy(true);
    try {
      const result = await sendRegistrationOtp(email.trim().toLowerCase(), role);
      setResendIn(Math.max(0, Math.ceil(result.resend_after || 0)));
      setOtpCode("");
      setOtpSent(true);
    } catch (err) {
      setOtpError(extractError(err));
    } finally {
      setOtpBusy(false);
    }
  };

  const verifyOtp = async () => {
    if (!/^\d{6}$/.test(otpCode.trim())) {
      setOtpError("Enter the 6-digit OTP from your email.");
      return;
    }
    setOtpError("");
    setError("");
    setOtpBusy(true);
    try {
      const token = await verifyRegistrationOtp(email.trim().toLowerCase(), otpCode.trim());
      if (!token) {
        setOtpError("Verification failed. Please request a new code.");
        return;
      }
      setEmailToken(token);
      setOtpCode("");
      setResendIn(0);
    } catch (err) {
      setOtpError(extractError(err));
    } finally {
      setOtpBusy(false);
    }
  };

  const submit = async () => {
    setError("");
    if (!emailToken) {
      setError("Verify your email with the OTP before submitting.");
      return;
    }
    if (!options) {
      setError("Find your school first.");
      return;
    }
    if (!firstName.trim()) {
      setError("Enter your first name.");
      return;
    }
    if (password.length < 10) {
      setError("Password must be at least 10 characters.");
      return;
    }
    if (!isStudent && selectedCourseIds.length === 0 && classLevels.length === 0) {
      setError("Select at least one class you can teach.");
      return;
    }
    setSubmitBusy(true);
    try {
      const response = await submitRegistration({
        school_code: options.school.code,
        role,
        email: email.trim().toLowerCase(),
        email_token: emailToken,
        password,
        first_name: firstName.trim(),
        last_name: lastName.trim() || undefined,
        phone: phone.trim() || undefined,
        gender: gender || undefined,
        caste_category: casteCategory || undefined,
        state_code: stateCode || undefined,
        ...(isStudent
          ? {
              class_level: classLevel || undefined,
              date_of_birth: dateOfBirth || undefined,
              father_name: fatherName.trim() || undefined,
              mother_name: motherName.trim() || undefined,
              guardian_phone: guardianPhone.trim() || undefined,
              address: address.trim() || undefined,
              course_id: courseId || undefined,
              academic_year_id: academicYearId || undefined,
            }
          : {
              qualification: qualification.trim() || undefined,
              experience: experience || undefined,
              course_ids: selectedCourseIds,
              class_levels: classLevels,
            }),
      });
      setSuccessDetail(response.detail || "Your registration was submitted.");
    } catch (err) {
      setError(extractError(err));
    } finally {
      setSubmitBusy(false);
    }
  };

  if (successDetail) {
    return (
      <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
        <View style={styles.centered}>
          <View style={styles.successIconWrap}>
            <Ionicons name="checkmark-circle" size={48} color={colors.success} />
          </View>
          <Text style={styles.successTitle}>Request sent for review</Text>
          <Text style={styles.successBody}>{successDetail}</Text>
          <Text style={styles.successHint}>
            Your school administrator will review your request. Approved profiles need a class or teaching
            assignment before sign-in is enabled.
          </Text>
          <Pressable style={styles.submitButton} onPress={() => navigation.navigate("Login", { portalSlug: role })}>
            <Text style={styles.submitButtonText}>Go to {role} sign in</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <Pressable style={styles.backButton} onPress={() => navigation.goBack()} hitSlop={10}>
          <Ionicons name="arrow-back" size={20} color="#ffffff" />
        </Pressable>
        <View style={styles.heroIconWrap}>
          <Ionicons name={isStudent ? "school" : "easel"} size={22} color="#ffffff" />
        </View>
        <Text style={styles.title}>{isStudent ? "Student registration" : "Teacher registration"}</Text>
        <Text style={styles.subtitle}>
          {isStudent
            ? "Enter your admission details, parents' details, course and academic year."
            : "Share your contact, qualification and the courses you can teach."}
        </Text>
      </LinearGradient>
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
          <View style={styles.formCard}>
          <Text style={styles.sectionLabel}>01 · School</Text>
          <Text style={styles.label}>School registration code</Text>
          <View style={styles.row}>
            <TextInput
              style={[styles.input, styles.rowInput]}
              value={schoolCode}
              editable={!busy}
              onChangeText={(text) => {
                const next = text.toUpperCase().trim();
                if (next === schoolCode) return;
                setSchoolCode(next);
                setOptions(null);
                setCourseId("");
                setAcademicYearId("");
                setSelectedCourseIds([]);
                setError("");
              }}
              autoCapitalize="characters"
              placeholder="Ask your school office"
            />
            <Pressable style={styles.lookupButton} onPress={() => void lookupSchool()} disabled={busy || !schoolCode || !!options}>
              {lookupBusy ? <ActivityIndicator color={colors.primaryText} /> : <Text style={styles.lookupButtonText}>Find</Text>}
            </Pressable>
          </View>
          {options && (
            <View style={styles.infoBox}>
              <Ionicons name="checkmark-circle" size={16} color={colors.info} />
              <Text style={styles.infoBoxText}>School verified: {options.school.name} ({options.school.code})</Text>
            </View>
          )}

          {options && (
            <>
              <Text style={styles.sectionLabel}>02 · Your details</Text>
              <Text style={styles.label}>First name</Text>
              <TextInput style={styles.input} value={firstName} onChangeText={setFirstName} autoCapitalize="words" />

              <Text style={styles.label}>Last name{isStudent ? "" : " (optional)"}</Text>
              <TextInput style={styles.input} value={lastName} onChangeText={setLastName} autoCapitalize="words" />

              <Text style={styles.label}>Email address</Text>
              <TextInput
                style={styles.input}
                value={email}
                onChangeText={changeEmail}
                autoCapitalize="none"
                keyboardType="email-address"
                editable={!emailToken && !busy}
              />
              {!emailToken && (
                <Pressable style={styles.secondaryButton} onPress={() => void sendOtp()} disabled={busy || !email.trim() || resendIn > 0}>
                  <Text style={styles.secondaryButtonText}>{resendIn > 0 ? `Resend OTP in ${resendIn}s` : otpSent ? "Resend OTP" : "Send OTP"}</Text>
                </Pressable>
              )}
              {otpSent && !emailToken && (
                <>
                  <Text style={styles.label}>Enter the 6-digit OTP sent to your email</Text>
                  <View style={styles.row}>
                    <TextInput
                      style={[styles.input, styles.rowInput]}
                      value={otpCode}
                      editable={!busy}
                      onChangeText={setOtpCode}
                      keyboardType="number-pad"
                      maxLength={6}
                    />
                    <Pressable style={styles.lookupButton} onPress={() => void verifyOtp()} disabled={busy}>
                      {otpBusy ? <ActivityIndicator color={colors.primaryText} /> : <Text style={styles.lookupButtonText}>Verify</Text>}
                    </Pressable>
                  </View>
                </>
              )}
              {otpError ? (
                <View style={styles.errorBox}>
                  <Text style={styles.errorBoxText}>{otpError}</Text>
                </View>
              ) : null}
              {emailToken ? (
                <View style={styles.infoBox}>
                  <Ionicons name="checkmark-circle" size={16} color={colors.info} />
                  <Text style={styles.infoBoxText}>Email verified</Text>
                  <Pressable disabled={busy} onPress={() => changeEmail(email)} hitSlop={8}>
                    <Text style={styles.secondaryButtonText}>Change</Text>
                  </Pressable>
                </View>
              ) : null}

              <Text style={styles.label}>Create password</Text>
              <TextInput style={styles.input} value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" />
              <Text style={styles.hint}>At least 10 characters; avoid common passwords.</Text>

              <Text style={styles.label}>Gender</Text>
              <View style={styles.chipRow}>
                {GENDERS.map((g) => (
                  <Chip key={g.value} label={g.label} selected={gender === g.value} onPress={() => setGender(g.value)} />
                ))}
              </View>

              <Text style={styles.label}>Caste category</Text>
              <TextInput style={styles.input} value={casteCategory} onChangeText={setCasteCategory} placeholder="e.g. General, OBC, SC, ST" />

              <Text style={styles.label}>State</Text>
              <TextInput style={styles.input} value={stateCode} onChangeText={setStateCode} placeholder="e.g. UP, BR, MH" autoCapitalize="characters" />

              {isStudent ? (
                <>
                  <Text style={styles.label}>Class</Text>
                  <TextInput style={styles.input} value={classLevel} onChangeText={setClassLevel} placeholder="e.g. 10" keyboardType="number-pad" />

                  <Text style={styles.label}>Date of birth</Text>
                  <TextInput style={styles.input} value={dateOfBirth} onChangeText={setDateOfBirth} placeholder="YYYY-MM-DD" />

                  <Text style={styles.label}>Father&apos;s name</Text>
                  <TextInput style={styles.input} value={fatherName} onChangeText={setFatherName} autoCapitalize="words" />

                  <Text style={styles.label}>Mother&apos;s name</Text>
                  <TextInput style={styles.input} value={motherName} onChangeText={setMotherName} autoCapitalize="words" />

                  <Text style={styles.label}>Parent phone</Text>
                  <TextInput style={styles.input} value={guardianPhone} onChangeText={setGuardianPhone} keyboardType="phone-pad" maxLength={10} />

                  <Text style={styles.label}>Student phone (optional)</Text>
                  <TextInput style={styles.input} value={phone} onChangeText={setPhone} keyboardType="phone-pad" maxLength={10} />

                  <Text style={styles.label}>Full address</Text>
                  <TextInput style={[styles.input, styles.multilineInput]} value={address} onChangeText={setAddress} multiline />

                  {(options.courses.length > 0 || options.academic_years.length > 0) && (
                    <>
                      <Text style={styles.sectionLabel}>03 · Course & academic year</Text>
                      {options.courses.length > 0 && (
                        <>
                          <Text style={styles.label}>Applying for course</Text>
                          <View style={styles.chipRow}>
                            {options.courses.map((course) => (
                              <Chip
                                key={course.id}
                                label={`${course.name} (${course.code})`}
                                selected={courseId === course.id}
                                onPress={() => setCourseId(course.id)}
                              />
                            ))}
                          </View>
                        </>
                      )}
                      {options.academic_years.length > 0 && (
                        <>
                          <Text style={styles.label}>Academic year</Text>
                          <View style={styles.chipRow}>
                            {options.academic_years.map((year) => (
                              <Chip key={year.id} label={year.name} selected={academicYearId === year.id} onPress={() => setAcademicYearId(year.id)} />
                            ))}
                          </View>
                        </>
                      )}
                    </>
                  )}
                </>
              ) : (
                <>
                  <Text style={styles.label}>Phone number</Text>
                  <TextInput style={styles.input} value={phone} onChangeText={setPhone} keyboardType="phone-pad" maxLength={10} />

                  <Text style={styles.label}>Highest qualification</Text>
                  <TextInput style={styles.input} value={qualification} onChangeText={setQualification} placeholder="e.g. M.Sc., B.Ed." />

                  <Text style={styles.label}>Teaching experience</Text>
                  <View style={styles.chipRow}>
                    {EXPERIENCE_OPTIONS.map((exp) => (
                      <Chip key={exp.value} label={exp.label} selected={experience === exp.value} onPress={() => setExperience(exp.value)} />
                    ))}
                  </View>

                  <Text style={styles.label}>Classes you can teach</Text>
                  <View style={styles.chipRow}>
                    {TEACHER_CLASS_LEVELS.map((level) => (
                      <Chip key={level} label={level} selected={classLevels.includes(level)} onPress={() => toggleClassLevel(level)} />
                    ))}
                  </View>

                  {options.courses.length > 0 && (
                    <>
                      <Text style={styles.label}>Courses at this school (optional)</Text>
                      <View style={styles.chipRow}>
                        {options.courses.map((course) => (
                          <Chip
                            key={course.id}
                            label={course.name}
                            selected={selectedCourseIds.includes(course.id)}
                            onPress={() =>
                              setSelectedCourseIds((current) =>
                                current.includes(course.id) ? current.filter((id) => id !== course.id) : [...current, course.id]
                              )
                            }
                          />
                        ))}
                      </View>
                    </>
                  )}
                </>
              )}
            </>
          )}

          {error ? (
            <View style={styles.errorBox}>
              <Ionicons name="alert-circle" size={16} color={colors.danger} />
              <Text style={styles.errorBoxText}>{error}</Text>
            </View>
          ) : null}

          <Text style={styles.disclaimer}>
            Registration is reviewed by the school. Your account stays inactive until the school places and
            activates your profile.
          </Text>

          <Pressable
            style={[styles.submitButton, !canSubmit && styles.submitButtonDisabled]}
            onPress={() => void submit()}
            disabled={!canSubmit}
          >
            {submitBusy ? <ActivityIndicator color={colors.primaryText} /> : <Text style={styles.submitButtonText}>Submit registration</Text>}
          </Pressable>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  hero: {
    paddingTop: 20,
    paddingBottom: 28,
    paddingHorizontal: 24,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 16,
  },
  heroIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 12,
  },
  scrollContent: { padding: 20, paddingBottom: 48 },
  formCard: {
    backgroundColor: colors.surface,
    borderRadius: 20,
    padding: 20,
    marginTop: -20,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.1,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 6 },
    elevation: 3,
  },
  title: { fontSize: 22, fontWeight: "800", color: "#ffffff" },
  subtitle: { marginTop: 6, fontSize: 13, color: "rgba(255,255,255,0.85)", lineHeight: 18 },
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginTop: 20,
    marginBottom: 10,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  label: { marginBottom: 6, fontSize: 13, fontWeight: "600", color: colors.text },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 14,
  },
  multilineInput: { minHeight: 80, textAlignVertical: "top" },
  hint: { marginTop: -8, marginBottom: 14, fontSize: 11, color: colors.textMuted, lineHeight: 16 },
  row: { flexDirection: "row", gap: 10, alignItems: "flex-start" },
  rowInput: { flex: 1 },
  lookupButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingHorizontal: 18,
    paddingVertical: 12,
    justifyContent: "center",
    alignItems: "center",
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  lookupButtonText: { color: colors.primaryText, fontWeight: "700", fontSize: 14 },
  secondaryButton: {
    alignSelf: "flex-start",
    borderWidth: 1,
    borderColor: colors.primary,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 8,
    marginBottom: 14,
  },
  secondaryButtonText: { color: colors.primary, fontWeight: "700", fontSize: 13 },
  infoBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.infoBorder,
    backgroundColor: colors.infoBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 14,
  },
  infoBoxText: { flex: 1, fontSize: 13, color: colors.info, fontWeight: "600" },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.background },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 13, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  errorBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
    borderRadius: 12,
    padding: 12,
    marginTop: 8,
    marginBottom: 8,
  },
  errorBoxText: { flex: 1, fontSize: 13, color: colors.danger },
  disclaimer: { fontSize: 11, color: colors.textMuted, lineHeight: 16, marginTop: 12, marginBottom: 16 },
  submitButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 15,
    alignItems: "center",
    justifyContent: "center",
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  submitButtonDisabled: { opacity: 0.6, shadowOpacity: 0 },
  submitButtonText: { color: colors.primaryText, fontSize: 15, fontWeight: "700" },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, gap: 12 },
  successIconWrap: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: colors.successBg,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 8,
  },
  successTitle: { fontSize: 20, fontWeight: "800", color: colors.text },
  successBody: { fontSize: 14, color: colors.text, textAlign: "center", lineHeight: 20 },
  successHint: { fontSize: 12, color: colors.textMuted, textAlign: "center", lineHeight: 18, marginBottom: 12 },
});
