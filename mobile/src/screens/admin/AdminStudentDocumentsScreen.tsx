import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  StudentRecordRow,
  fetchAllStudents,
  fetchStudentRecord,
  issueStudentCertificate,
  recordStudentWithdrawal,
  saveStudentDocument,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const DOC_KINDS = ["birth", "prior_record", "address", "other"] as const;

export default function AdminStudentDocumentsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchAllStudents);
  const [search, setSearch] = useState("");
  const [studentId, setStudentId] = useState<string | null>(null);
  const [studentLabel, setStudentLabel] = useState("");
  const [record, setRecord] = useState<StudentRecordRow | null>(null);
  const [recordError, setRecordError] = useState("");

  const [docKind, setDocKind] = useState<(typeof DOC_KINDS)[number]>("birth");
  const [docReference, setDocReference] = useState("");
  const [docVerified, setDocVerified] = useState(false);
  const [docBusy, setDocBusy] = useState(false);
  const [docError, setDocError] = useState("");

  const [leftOn, setLeftOn] = useState("");
  const [reason, setReason] = useState("");
  const [withdrawalBusy, setWithdrawalBusy] = useState(false);
  const [withdrawalError, setWithdrawalError] = useState("");

  const [certBusy, setCertBusy] = useState(false);
  const [certError, setCertError] = useState("");

  const filteredStudents = useMemo(() => {
    if (state.status !== "ready") return [];
    const q = search.trim().toLowerCase();
    if (!q) return [];
    return state.data
      .filter((s) => `${s.user.first_name} ${s.user.last_name} ${s.admission_no}`.toLowerCase().includes(q))
      .slice(0, 20);
  }, [state, search]);

  const pickStudent = async (id: string, label: string) => {
    setStudentId(id);
    setStudentLabel(label);
    setSearch(label);
    setRecord(null);
    setRecordError("");
    try {
      setRecord(await fetchStudentRecord(id));
    } catch {
      setRecordError("Could not load this student's records.");
    }
  };

  const reloadRecord = async () => {
    if (!studentId) return;
    try {
      setRecord(await fetchStudentRecord(studentId));
    } catch {
      setRecordError("Could not load this student's records.");
    }
  };

  const saveDoc = async () => {
    if (!studentId || !docReference.trim()) {
      setDocError("Enter a reference for this document.");
      return;
    }
    setDocError("");
    setDocBusy(true);
    try {
      setRecord(await saveStudentDocument(studentId, { kind: docKind, reference: docReference.trim(), verified: docVerified }));
      setDocReference("");
      setDocVerified(false);
    } catch (err) {
      setDocError(err instanceof ApiError ? "Could not save that document." : "Check your connection and try again.");
    } finally {
      setDocBusy(false);
    }
  };

  const recordWithdrawal = async () => {
    if (!studentId || !leftOn.trim() || !reason.trim()) {
      setWithdrawalError("Enter the leaving date (YYYY-MM-DD) and reason.");
      return;
    }
    setWithdrawalError("");
    setWithdrawalBusy(true);
    try {
      setRecord(await recordStudentWithdrawal(studentId, { left_on: leftOn.trim(), reason: reason.trim() }));
      setLeftOn("");
      setReason("");
    } catch (err) {
      setWithdrawalError(err instanceof ApiError ? "Could not record the withdrawal." : "Check your connection and try again.");
    } finally {
      setWithdrawalBusy(false);
    }
  };

  const issueCert = async (kind: "transfer" | "bonafide") => {
    if (!studentId) return;
    setCertError("");
    setCertBusy(true);
    try {
      setRecord(await issueStudentCertificate(studentId, kind));
    } catch (err) {
      setCertError(err instanceof ApiError ? "Could not issue that certificate." : "Check your connection and try again.");
    } finally {
      setCertBusy(false);
    }
  };

  return (
    <ScreenShell title="Student Documents" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>Find a student</Text>
        <TextInput
          style={styles.input}
          placeholder="Search by name or admission no"
          placeholderTextColor={colors.textMuted}
          value={search}
          onChangeText={(t) => {
            setSearch(t);
            setStudentId(null);
            setRecord(null);
          }}
        />
        {!studentId && search.trim().length > 0 && (
          <View style={styles.chipRow}>
            {filteredStudents.map((s) => (
              <Pressable
                key={s.id}
                style={styles.chip}
                onPress={() => void pickStudent(s.id, `${s.user.first_name} ${s.user.last_name}`.trim())}
              >
                <Text style={styles.chipText}>
                  {s.user.first_name} {s.user.last_name} · {s.admission_no}
                </Text>
              </Pressable>
            ))}
            {filteredStudents.length === 0 && <Text style={styles.hint}>No matching students.</Text>}
          </View>
        )}
      </View>

      {recordError ? (
        <View style={shellStyles.card}>
          <Text style={styles.formError}>{recordError}</Text>
        </View>
      ) : null}

      {record && (
        <>
          <View style={shellStyles.card}>
            <View style={shellStyles.listRowHeader}>
              <Text style={shellStyles.listRowPrimary}>{record.student_name}</Text>
              {record.withdrawal ? <Pill label="withdrawn" tone="bad" /> : <Pill label="active" tone="good" />}
            </View>
            <Text style={shellStyles.listRowSecondary}>Admission no: {record.admission_no}</Text>

            <Text style={styles.subLabel}>Documents on file</Text>
            {record.documents.length === 0 && <EmptyText>No documents on file.</EmptyText>}
            {record.documents.map((doc) => (
              <View key={doc.kind} style={shellStyles.listRow}>
                <Text style={shellStyles.listRowSecondary}>{doc.kind.replace("_", " ")}: {doc.reference}</Text>
                <Pill label={doc.verified ? "verified" : "unverified"} tone={doc.verified ? "good" : "neutral"} />
              </View>
            ))}

            <View style={styles.divider} />
            <Text style={styles.subLabel}>Add / update a document</Text>
            <View style={styles.chipRow}>
              {DOC_KINDS.map((k) => (
                <Pressable key={k} style={[styles.chip, docKind === k && styles.chipSelected]} onPress={() => setDocKind(k)}>
                  <Text style={[styles.chipText, docKind === k && styles.chipTextSelected]}>{k.replace("_", " ")}</Text>
                </Pressable>
              ))}
            </View>
            <TextInput style={styles.input} placeholder="Reference (file no. / description)" placeholderTextColor={colors.textMuted} value={docReference} onChangeText={setDocReference} />
            <Pressable style={styles.checkRow} onPress={() => setDocVerified((v) => !v)}>
              <View style={[styles.checkbox, docVerified && styles.checkboxChecked]} />
              <Text style={styles.subLabel}>Mark as verified</Text>
            </Pressable>
            {docError ? <Text style={styles.formError}>{docError}</Text> : null}
            <Pressable style={[styles.submitButton, docBusy && styles.submitButtonDisabled]} disabled={docBusy} onPress={() => void saveDoc()}>
              <Text style={styles.submitButtonText}>{docBusy ? "Saving…" : "Save document"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Certificates</Text>
            {record.certificates.length === 0 && <EmptyText>No certificates issued yet.</EmptyText>}
            {record.certificates.map((c) => (
              <View key={c.id} style={shellStyles.listRowStacked}>
                <Text style={shellStyles.listRowPrimary}>{c.kind} · {c.number}</Text>
                <Text style={shellStyles.listRowSecondary}>Issued {c.issued_on}</Text>
              </View>
            ))}
            {certError ? <Text style={styles.formError}>{certError}</Text> : null}
            <View style={styles.actionRow}>
              <Pressable style={[styles.actionChip, certBusy && styles.submitButtonDisabled]} disabled={certBusy} onPress={() => void issueCert("bonafide")}>
                <Text style={styles.actionChipText}>Issue bonafide</Text>
              </Pressable>
              <Pressable style={[styles.actionChip, certBusy && styles.submitButtonDisabled]} disabled={certBusy} onPress={() => void issueCert("transfer")}>
                <Text style={styles.actionChipText}>Issue transfer</Text>
              </Pressable>
            </View>
          </View>

          {!record.withdrawal && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Record withdrawal</Text>
              <Text style={styles.hint}>This deactivates the student's profile, ID card and parent links. It cannot be easily undone.</Text>
              <TextInput style={styles.input} placeholder="Left on (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={leftOn} onChangeText={setLeftOn} />
              <TextInput style={[styles.input, styles.multiline]} placeholder="Reason" placeholderTextColor={colors.textMuted} value={reason} onChangeText={setReason} multiline />
              {withdrawalError ? <Text style={styles.formError}>{withdrawalError}</Text> : null}
              <Pressable style={[styles.dangerButton, withdrawalBusy && styles.submitButtonDisabled]} disabled={withdrawalBusy} onPress={() => void recordWithdrawal()}>
                <Text style={styles.submitButtonText}>{withdrawalBusy ? "Recording…" : "Record withdrawal"}</Text>
              </Pressable>
            </View>
          )}
          {record.withdrawal && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Withdrawal on file</Text>
              <Text style={shellStyles.listRowSecondary}>Left on {record.withdrawal.left_on}</Text>
              <Text style={shellStyles.listRowDescription}>{record.withdrawal.reason}</Text>
            </View>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  subLabel: { fontSize: 12, fontWeight: "600", color: colors.textMuted, marginTop: 10, marginBottom: 6 },
  hint: { fontSize: 11, color: colors.textMuted, marginBottom: 8 },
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
  multiline: { minHeight: 60, textAlignVertical: "top" },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 10 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  checkRow: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 10 },
  checkbox: { width: 18, height: 18, borderRadius: 4, borderWidth: 1, borderColor: colors.border },
  checkboxChecked: { backgroundColor: colors.primary, borderColor: colors.primary },
  divider: { height: 1, backgroundColor: colors.border, marginVertical: 4 },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  dangerButton: { backgroundColor: colors.danger, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  actionRow: { flexDirection: "row", gap: 8, marginTop: 8 },
  actionChip: { backgroundColor: colors.infoBg, borderRadius: 8, paddingVertical: 9, paddingHorizontal: 14 },
  actionChipText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
});
