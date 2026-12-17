import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  createLibraryBook,
  createLibraryLoan,
  fetchAllStudents,
  fetchLibraryBooks,
  fetchLibraryLoans,
  returnLibraryLoan,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

type Tab = "books" | "loans";

async function load() {
  const [books, loans, students] = await Promise.all([fetchLibraryBooks(), fetchLibraryLoans(), fetchAllStudents()]);
  return { books, loans, students };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AdminLibraryScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [tab, setTab] = useState<Tab>("books");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [bookTitle, setBookTitle] = useState("");
  const [bookAuthor, setBookAuthor] = useState("");
  const [bookCopies, setBookCopies] = useState("1");

  const [loanBookId, setLoanBookId] = useState<string | null>(null);
  const [loanStudentId, setLoanStudentId] = useState<string | null>(null);
  const [loanDueOn, setLoanDueOn] = useState("");

  const withSubmit = async (fn: () => Promise<void>) => {
    setFormError("");
    setSubmitting(true);
    try {
      await fn();
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not save. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Library" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={styles.chipRow}>
            {(["books", "loans"] as Tab[]).map((t) => (
              <Chip key={t} label={t} selected={tab === t} onPress={() => setTab(t)} />
            ))}
          </View>

          {tab === "books" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Add book</Text>
              <TextInput style={styles.input} placeholder="Title" placeholderTextColor={colors.textMuted} value={bookTitle} onChangeText={setBookTitle} />
              <TextInput style={styles.input} placeholder="Author" placeholderTextColor={colors.textMuted} value={bookAuthor} onChangeText={setBookAuthor} />
              <TextInput style={styles.input} placeholder="Copies" placeholderTextColor={colors.textMuted} value={bookCopies} onChangeText={setBookCopies} keyboardType="numeric" />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!bookTitle.trim()) throw new ApiError(400, {});
                    const copies = Number(bookCopies) || 1;
                    await createLibraryBook({ title: bookTitle.trim(), author: bookAuthor.trim(), total_copies: copies, available_copies: copies });
                    setBookTitle("");
                    setBookAuthor("");
                    setBookCopies("1");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add book"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Catalog</Text>
              {state.data.books.length === 0 && <EmptyText>No books yet.</EmptyText>}
              {state.data.books.map((b) => (
                <View key={b.id} style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{b.title}</Text>
                    <Pill label={`${b.available_copies}/${b.total_copies}`} tone={b.available_copies > 0 ? "good" : "bad"} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>{b.author || "Unknown author"}</Text>
                </View>
              ))}
            </View>
          )}

          {tab === "loans" && (
            <>
              <View style={shellStyles.card}>
                <Text style={styles.formLabel}>Issue a book</Text>
                <View style={styles.chipRow}>
                  {state.data.books
                    .filter((b) => b.available_copies > 0)
                    .map((b) => (
                      <Chip key={b.id} label={b.title} selected={loanBookId === b.id} onPress={() => setLoanBookId(b.id)} />
                    ))}
                </View>
                <View style={styles.chipRow}>
                  {state.data.students.slice(0, 50).map((s) => (
                    <Chip
                      key={s.id}
                      label={`${s.user.first_name} ${s.user.last_name}`}
                      selected={loanStudentId === s.id}
                      onPress={() => setLoanStudentId(s.id)}
                    />
                  ))}
                </View>
                <TextInput style={styles.input} placeholder="Due date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={loanDueOn} onChangeText={setLoanDueOn} />
                {formError ? <Text style={styles.formError}>{formError}</Text> : null}
                <Pressable
                  style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                  disabled={submitting}
                  onPress={() =>
                    void withSubmit(async () => {
                      if (!loanBookId || !loanStudentId || !loanDueOn) throw new ApiError(400, {});
                      await createLibraryLoan({ book: loanBookId, student: loanStudentId, due_on: loanDueOn });
                      setLoanDueOn("");
                    })
                  }
                >
                  <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Issue loan"}</Text>
                </Pressable>
              </View>

              <View style={shellStyles.card}>
                {state.data.loans.length === 0 && <EmptyText>No loans yet.</EmptyText>}
                {state.data.loans.map((loan) => (
                  <View key={loan.id} style={shellStyles.listRowStacked}>
                    <View style={shellStyles.listRowHeader}>
                      <Text style={shellStyles.listRowPrimary}>{loan.book_title}</Text>
                      <Pill label={loan.is_open ? "On loan" : "Returned"} tone={loan.is_open ? "neutral" : "good"} />
                    </View>
                    <Text style={shellStyles.listRowSecondary}>
                      {loan.student_name} · Due {loan.due_on}
                      {loan.returned_on ? ` · Returned ${loan.returned_on}` : ""}
                    </Text>
                    {loan.is_open && (
                      <Pressable
                        style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                        onPress={() =>
                          void withSubmit(async () => {
                            await returnLibraryLoan(loan.id);
                          })
                        }
                      >
                        <Text style={styles.linkButtonText}>Mark returned</Text>
                      </Pressable>
                    )}
                  </View>
                ))}
              </View>
            </>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  listHeading: { marginTop: 16 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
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
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  actionChip: {
    alignSelf: "flex-start",
    backgroundColor: colors.infoBg,
    borderRadius: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
    marginTop: 8,
  },
  actionChipPressed: { opacity: 0.7 },
});
