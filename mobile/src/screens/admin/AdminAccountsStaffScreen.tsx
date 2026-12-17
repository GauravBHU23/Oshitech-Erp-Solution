import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createAccountantStaff, fetchSchools } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function AdminAccountsStaffScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchSchools);
  const [schoolId, setSchoolId] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [created, setCreated] = useState<{ id: string; email: string } | null>(null);

  const submit = async () => {
    setFormError("");
    setCreated(null);
    if (!schoolId || !email.trim() || !firstName.trim() || !password) {
      setFormError("Choose a school and enter email, first name, and password.");
      return;
    }
    setSubmitting(true);
    try {
      const result = await createAccountantStaff(schoolId, {
        email: email.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        phone: phone.trim(),
        password,
      });
      setCreated(result);
      setEmail("");
      setFirstName("");
      setLastName("");
      setPhone("");
      setPassword("");
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not create that account. The email may already be in use." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Accounts Staff" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <View style={shellStyles.card}>
          <Text style={styles.formLabel}>Create an accountant account</Text>

          {state.data.length === 0 && <EmptyText>No schools found.</EmptyText>}
          <View style={styles.chipRow}>
            {state.data.map((school) => (
              <Pressable key={school.id} style={[styles.chip, schoolId === school.id && styles.chipSelected]} onPress={() => setSchoolId(school.id)}>
                <Text style={[styles.chipText, schoolId === school.id && styles.chipTextSelected]}>{school.name}</Text>
              </Pressable>
            ))}
          </View>

          <TextInput style={styles.input} placeholder="Email" placeholderTextColor={colors.textMuted} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
          <TextInput style={styles.input} placeholder="First name" placeholderTextColor={colors.textMuted} value={firstName} onChangeText={setFirstName} />
          <TextInput style={styles.input} placeholder="Last name (optional)" placeholderTextColor={colors.textMuted} value={lastName} onChangeText={setLastName} />
          <TextInput style={styles.input} placeholder="Phone (optional)" placeholderTextColor={colors.textMuted} value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
          <TextInput style={styles.input} placeholder="Password" placeholderTextColor={colors.textMuted} value={password} onChangeText={setPassword} secureTextEntry />

          {formError ? <Text style={styles.formError}>{formError}</Text> : null}
          {created ? <Text style={styles.successText}>Created accountant account for {created.email}.</Text> : null}
          <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
            <Text style={styles.submitButtonText}>{submitting ? "Creating…" : "Create account"}</Text>
          </Pressable>

          <Text style={styles.hint}>
            There is no account list here yet — newly created accountants can sign in immediately with the email and
            password above. Check Audit Logs to confirm an account was created.
          </Text>
        </View>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  hint: { fontSize: 11, color: colors.textMuted, marginTop: 10 },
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
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  successText: { fontSize: 12, color: colors.success, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
