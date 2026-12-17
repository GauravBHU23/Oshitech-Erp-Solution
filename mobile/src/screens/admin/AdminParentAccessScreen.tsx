import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  TeacherStudentRow,
  createParentLink,
  deleteParentLink,
  fetchAllStudents,
  fetchParentLinks,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [links, students] = await Promise.all([fetchParentLinks(), fetchAllStudents()]);
  return { links, students };
}

export default function AdminParentAccessScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [studentId, setStudentId] = useState<string | null>(null);
  const [studentSearch, setStudentSearch] = useState("");
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [removingId, setRemovingId] = useState<string | null>(null);

  const filteredStudents = useMemo(() => {
    if (state.status !== "ready") return [] as TeacherStudentRow[];
    const q = studentSearch.trim().toLowerCase();
    if (!q) return state.data.students.slice(0, 20);
    return state.data.students
      .filter((s) => `${s.user.first_name} ${s.user.last_name} ${s.admission_no}`.toLowerCase().includes(q))
      .slice(0, 20);
  }, [state, studentSearch]);

  const submit = async () => {
    setFormError("");
    if (!studentId || !email.trim() || !firstName.trim()) {
      setFormError("Choose a student and enter the parent's email and first name.");
      return;
    }
    setSubmitting(true);
    try {
      await createParentLink({
        student: studentId,
        email: email.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim() || undefined,
        phone: phone.trim() || undefined,
        password: password || undefined,
      });
      setStudentId(null);
      setStudentSearch("");
      setEmail("");
      setFirstName("");
      setLastName("");
      setPhone("");
      setPassword("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not link that parent. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const remove = async (id: string) => {
    setRemovingId(id);
    try {
      await deleteParentLink(id);
      await reload();
    } catch {
      // best-effort — list simply still shows the link on next refresh
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <ScreenShell title="Parent Access" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Link a parent to a student</Text>

            <TextInput
              style={styles.input}
              placeholder="Search student by name or admission no"
              placeholderTextColor={colors.textMuted}
              value={studentSearch}
              onChangeText={(t) => {
                setStudentSearch(t);
                setStudentId(null);
              }}
            />
            {!studentId && (
              <View style={styles.chipRow}>
                {filteredStudents.map((s) => (
                  <Pressable
                    key={s.id}
                    style={styles.chip}
                    onPress={() => {
                      setStudentId(s.id);
                      setStudentSearch(`${s.user.first_name} ${s.user.last_name}`.trim());
                    }}
                  >
                    <Text style={styles.chipText}>
                      {s.user.first_name} {s.user.last_name} · {s.admission_no}
                    </Text>
                  </Pressable>
                ))}
                {filteredStudents.length === 0 && <Text style={styles.hint}>No matching students.</Text>}
              </View>
            )}
            {studentId && (
              <View style={styles.chipRow}>
                <View style={[styles.chip, styles.chipSelected]}>
                  <Text style={[styles.chipText, styles.chipTextSelected]}>{studentSearch}</Text>
                </View>
              </View>
            )}

            <TextInput style={styles.input} placeholder="Parent email" placeholderTextColor={colors.textMuted} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
            <TextInput style={styles.input} placeholder="First name" placeholderTextColor={colors.textMuted} value={firstName} onChangeText={setFirstName} />
            <TextInput style={styles.input} placeholder="Last name (optional)" placeholderTextColor={colors.textMuted} value={lastName} onChangeText={setLastName} />
            <TextInput style={styles.input} placeholder="Phone (optional)" placeholderTextColor={colors.textMuted} value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
            <TextInput style={styles.input} placeholder="Password (required for a new parent account)" placeholderTextColor={colors.textMuted} value={password} onChangeText={setPassword} secureTextEntry />

            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
              <Text style={styles.submitButtonText}>{submitting ? "Linking…" : "Link parent"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {state.data.links.length === 0 && <EmptyText>No parent links yet.</EmptyText>}
            {state.data.links.map((link) => (
              <View key={link.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{link.parent.name}</Text>
                  <Pill label={link.is_active ? "active" : "inactive"} tone={link.is_active ? "good" : "bad"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>{link.parent.email}{link.parent.phone ? ` · ${link.parent.phone}` : ""}</Text>
                <Text style={shellStyles.listRowSecondary}>
                  Child: {link.student.name} · {link.student.classroom} · Roll {link.student.roll_no}
                </Text>
                {link.is_active && (
                  <Pressable
                    style={({ pressed }) => [styles.removeChip, pressed && styles.removeChipPressed]}
                    disabled={removingId === link.id}
                    onPress={() => void remove(link.id)}
                  >
                    <Text style={styles.removeChipText}>{removingId === link.id ? "Removing…" : "Remove access"}</Text>
                  </Pressable>
                )}
              </View>
            ))}
          </View>
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  hint: { fontSize: 12, color: colors.textMuted },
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
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  removeChip: { marginTop: 4, alignSelf: "flex-start", backgroundColor: colors.dangerBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  removeChipPressed: { opacity: 0.7 },
  removeChipText: { fontSize: 12, color: colors.danger, fontWeight: "600" },
});
