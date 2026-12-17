import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  createAcademicYear,
  createClassroom,
  createCourse,
  createSubject,
  createTeachingAssignment,
  fetchAcademicYears,
  fetchAllAssignments,
  fetchAllClassrooms,
  fetchAllTeachers,
  fetchCourses,
  fetchSubjects,
} from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

type Section = "years" | "courses" | "subjects" | "classrooms" | "assignments";

async function load() {
  const [years, courses, subjects, classrooms, assignments, teachers] = await Promise.all([
    fetchAcademicYears(),
    fetchCourses(),
    fetchSubjects(),
    fetchAllClassrooms(),
    fetchAllAssignments(),
    fetchAllTeachers(),
  ]);
  return { years, courses, subjects, classrooms, assignments, teachers };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AdminAcademicsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [section, setSection] = useState<Section>("years");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [yearName, setYearName] = useState("");
  const [yearStart, setYearStart] = useState("");
  const [yearEnd, setYearEnd] = useState("");

  const [courseName, setCourseName] = useState("");
  const [courseCode, setCourseCode] = useState("");

  const [subjectCourseId, setSubjectCourseId] = useState<string | null>(null);
  const [subjectName, setSubjectName] = useState("");
  const [subjectCode, setSubjectCode] = useState("");

  const [classroomCourseId, setClassroomCourseId] = useState<string | null>(null);
  const [classroomYearId, setClassroomYearId] = useState<string | null>(null);
  const [classroomSection, setClassroomSection] = useState("");
  const [classroomCapacity, setClassroomCapacity] = useState("40");

  const [assignClassroomId, setAssignClassroomId] = useState<string | null>(null);
  const [assignSubjectId, setAssignSubjectId] = useState<string | null>(null);
  const [assignTeacherId, setAssignTeacherId] = useState<string | null>(null);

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
    <ScreenShell title="Academics Setup" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={styles.chipRow}>
            {(["years", "courses", "subjects", "classrooms", "assignments"] as Section[]).map((s) => (
              <Chip key={s} label={s} selected={section === s} onPress={() => setSection(s)} />
            ))}
          </View>

          {section === "years" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>New academic year</Text>
              <TextInput style={styles.input} placeholder="Name (e.g. 2025-26)" placeholderTextColor={colors.textMuted} value={yearName} onChangeText={setYearName} />
              <TextInput style={styles.input} placeholder="Start date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={yearStart} onChangeText={setYearStart} />
              <TextInput style={styles.input} placeholder="End date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={yearEnd} onChangeText={setYearEnd} />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!yearName.trim() || !yearStart || !yearEnd) throw new ApiError(400, {});
                    await createAcademicYear({ name: yearName.trim(), start_date: yearStart, end_date: yearEnd });
                    setYearName("");
                    setYearStart("");
                    setYearEnd("");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add academic year"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing</Text>
              {state.data.years.length === 0 && <EmptyText>No academic years yet.</EmptyText>}
              {state.data.years.map((y) => (
                <View key={y.id} style={shellStyles.listRowStacked}>
                  <Text style={shellStyles.listRowPrimary}>{y.label}</Text>
                  <Text style={shellStyles.listRowSecondary}>
                    {y.start_date} – {y.end_date} {y.is_current ? "· Current" : ""}
                  </Text>
                </View>
              ))}
            </View>
          )}

          {section === "courses" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>New course / class</Text>
              <TextInput style={styles.input} placeholder="Name (e.g. Class 10)" placeholderTextColor={colors.textMuted} value={courseName} onChangeText={setCourseName} />
              <TextInput style={styles.input} placeholder="Code (e.g. C10)" placeholderTextColor={colors.textMuted} value={courseCode} onChangeText={setCourseCode} />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!courseName.trim() || !courseCode.trim()) throw new ApiError(400, {});
                    await createCourse({ name: courseName.trim(), code: courseCode.trim() });
                    setCourseName("");
                    setCourseCode("");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add course"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing</Text>
              {state.data.courses.length === 0 && <EmptyText>No courses yet.</EmptyText>}
              {state.data.courses.map((c) => (
                <View key={c.id} style={shellStyles.listRowStacked}>
                  <Text style={shellStyles.listRowPrimary}>{c.name}</Text>
                  <Text style={shellStyles.listRowSecondary}>{c.code}</Text>
                </View>
              ))}
            </View>
          )}

          {section === "subjects" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>New subject</Text>
              <View style={styles.chipRow}>
                {state.data.courses.map((c) => (
                  <Chip key={c.id} label={c.name} selected={subjectCourseId === c.id} onPress={() => setSubjectCourseId(c.id)} />
                ))}
              </View>
              <TextInput style={styles.input} placeholder="Subject name" placeholderTextColor={colors.textMuted} value={subjectName} onChangeText={setSubjectName} />
              <TextInput style={styles.input} placeholder="Code" placeholderTextColor={colors.textMuted} value={subjectCode} onChangeText={setSubjectCode} />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!subjectCourseId || !subjectName.trim() || !subjectCode.trim()) throw new ApiError(400, {});
                    await createSubject({ course: subjectCourseId, name: subjectName.trim(), code: subjectCode.trim() });
                    setSubjectName("");
                    setSubjectCode("");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add subject"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing</Text>
              {state.data.subjects.length === 0 && <EmptyText>No subjects yet.</EmptyText>}
              {state.data.subjects.map((s) => (
                <View key={s.id} style={shellStyles.listRowStacked}>
                  <Text style={shellStyles.listRowPrimary}>{s.name}</Text>
                  <Text style={shellStyles.listRowSecondary}>{s.code}</Text>
                </View>
              ))}
            </View>
          )}

          {section === "classrooms" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>New classroom</Text>
              <View style={styles.chipRow}>
                {state.data.courses.map((c) => (
                  <Chip key={c.id} label={c.name} selected={classroomCourseId === c.id} onPress={() => setClassroomCourseId(c.id)} />
                ))}
              </View>
              <View style={styles.chipRow}>
                {state.data.years.map((y) => (
                  <Chip key={y.id} label={y.label} selected={classroomYearId === y.id} onPress={() => setClassroomYearId(y.id)} />
                ))}
              </View>
              <TextInput style={styles.input} placeholder="Section (e.g. A)" placeholderTextColor={colors.textMuted} value={classroomSection} onChangeText={setClassroomSection} />
              <TextInput style={styles.input} placeholder="Capacity" placeholderTextColor={colors.textMuted} value={classroomCapacity} onChangeText={setClassroomCapacity} keyboardType="numeric" />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!classroomCourseId || !classroomYearId) throw new ApiError(400, {});
                    await createClassroom({
                      course: classroomCourseId,
                      academic_year: classroomYearId,
                      section: classroomSection.trim(),
                      capacity: Number(classroomCapacity) || 40,
                    });
                    setClassroomSection("");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add classroom"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing</Text>
              {state.data.classrooms.length === 0 && <EmptyText>No classrooms yet.</EmptyText>}
              {state.data.classrooms.map((c) => (
                <View key={c.id} style={shellStyles.listRowStacked}>
                  <Text style={shellStyles.listRowPrimary}>{c.label}</Text>
                  <Text style={shellStyles.listRowSecondary}>Capacity {c.capacity}</Text>
                </View>
              ))}
            </View>
          )}

          {section === "assignments" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Assign a teacher to a subject/classroom</Text>
              <View style={styles.chipRow}>
                {state.data.classrooms.map((c) => (
                  <Chip key={c.id} label={c.label} selected={assignClassroomId === c.id} onPress={() => setAssignClassroomId(c.id)} />
                ))}
              </View>
              <View style={styles.chipRow}>
                {state.data.subjects.map((s) => (
                  <Chip key={s.id} label={s.name} selected={assignSubjectId === s.id} onPress={() => setAssignSubjectId(s.id)} />
                ))}
              </View>
              <View style={styles.chipRow}>
                {state.data.teachers.map((t) => (
                  <Chip
                    key={t.id}
                    label={`${t.user.first_name} ${t.user.last_name}`}
                    selected={assignTeacherId === t.id}
                    onPress={() => setAssignTeacherId(t.id)}
                  />
                ))}
              </View>
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!assignClassroomId || !assignSubjectId || !assignTeacherId) throw new ApiError(400, {});
                    await createTeachingAssignment({ classroom: assignClassroomId, subject: assignSubjectId, teacher: assignTeacherId });
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Assign"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing assignments</Text>
              {state.data.assignments.length === 0 && <EmptyText>No assignments yet.</EmptyText>}
              {state.data.assignments.map((a) => {
                const subject = state.data.subjects.find((s) => s.id === a.subject);
                const classroom = state.data.classrooms.find((c) => c.id === a.classroom);
                const teacher = state.data.teachers.find((t) => t.id === a.teacher);
                return (
                  <View key={a.id} style={shellStyles.listRowStacked}>
                    <Text style={shellStyles.listRowPrimary}>{subject?.name ?? "Subject"} — {classroom?.label ?? "Classroom"}</Text>
                    <Text style={shellStyles.listRowSecondary}>
                      {teacher ? `${teacher.user.first_name} ${teacher.user.last_name}` : "Teacher"}
                    </Text>
                  </View>
                );
              })}
            </View>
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
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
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
});
