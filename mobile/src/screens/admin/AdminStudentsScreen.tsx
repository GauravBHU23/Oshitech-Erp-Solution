import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { colors } from "../../theme/colors";
import { ApiError, createStudent, fetchAllStudents } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function AdminStudentsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchAllStudents);
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [admissionNo, setAdmissionNo] = useState("");
  const [fatherName, setFatherName] = useState("");
  const [motherName, setMotherName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [showForm, setShowForm] = useState(false);

  const submit = async () => {
    setFormError("");
    if (!email.trim() || !firstName.trim() || !password || !admissionNo.trim() || !fatherName.trim() || !motherName.trim()) {
      setFormError("Email, first name, password, admission no, father & mother name are required.");
      return;
    }
    setSubmitting(true);
    try {
      await createStudent({
        email: email.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        password,
        admission_no: admissionNo.trim(),
        father_name: fatherName.trim(),
        mother_name: motherName.trim(),
      });
      setEmail("");
      setFirstName("");
      setLastName("");
      setPassword("");
      setAdmissionNo("");
      setFatherName("");
      setMotherName("");
      setShowForm(false);
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not create student. Check the fields (email/admission no may already exist)." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Students" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        <Pressable
          style={({ pressed }) => [styles.toggleButton, pressed && styles.toggleButtonPressed]}
          onPress={() => setShowForm((v) => !v)}
        >
          <Ionicons name={showForm ? "remove-circle-outline" : "add-circle-outline"} size={18} color={colors.primary} />
          <Text style={styles.formLabel}>{showForm ? "Hide form" : "Add student"}</Text>
          <Ionicons name={showForm ? "chevron-up" : "chevron-down"} size={16} color={colors.primary} style={styles.toggleChevron} />
        </Pressable>
        {showForm && (
          <>
            <TextInput style={styles.input} placeholder="Email" placeholderTextColor={colors.textMuted} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
            <TextInput style={styles.input} placeholder="First name" placeholderTextColor={colors.textMuted} value={firstName} onChangeText={setFirstName} />
            <TextInput style={styles.input} placeholder="Last name" placeholderTextColor={colors.textMuted} value={lastName} onChangeText={setLastName} />
            <TextInput style={styles.input} placeholder="Admission no." placeholderTextColor={colors.textMuted} value={admissionNo} onChangeText={setAdmissionNo} />
            <TextInput style={styles.input} placeholder="Father's name" placeholderTextColor={colors.textMuted} value={fatherName} onChangeText={setFatherName} />
            <TextInput style={styles.input} placeholder="Mother's name" placeholderTextColor={colors.textMuted} value={motherName} onChangeText={setMotherName} />
            <TextInput style={styles.input} placeholder="Temporary password" placeholderTextColor={colors.textMuted} value={password} onChangeText={setPassword} secureTextEntry />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
              <Text style={styles.submitButtonText}>{submitting ? "Creating…" : "Create student"}</Text>
            </Pressable>
          </>
        )}
      </View>

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No students yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((student) => (
            <View key={student.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {student.user.first_name} {student.user.last_name}
                </Text>
                <Pill label={student.is_active ? "Active" : "Inactive"} tone={student.is_active ? "good" : "bad"} />
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {student.classroom_name || "No classroom"} · Roll {student.roll_no} · Adm. {student.admission_no}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  toggleButton: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    alignSelf: "flex-start",
    backgroundColor: colors.infoBg,
    borderRadius: 10,
    paddingVertical: 10,
    paddingHorizontal: 14,
    marginBottom: 4,
  },
  toggleButtonPressed: { opacity: 0.7 },
  toggleChevron: { marginLeft: 2 },
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.primary },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 10,
  },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
