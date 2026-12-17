import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchCourses, fetchMyClassrooms, fetchMyTeachingAssignments, fetchSubjects } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [classrooms, assignments, subjects, courses] = await Promise.all([
    fetchMyClassrooms(),
    fetchMyTeachingAssignments(),
    fetchSubjects(),
    fetchCourses(),
  ]);
  const courseNameById = new Map(courses.map((c) => [c.id, c.name]));
  const subjectById = new Map(subjects.map((s) => [s.id, s]));
  const classroomById = new Map(classrooms.map((c) => [c.id, c]));
  return { classrooms, assignments, courseNameById, subjectById, classroomById };
}

export default function TeacherClassesScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);

  return (
    <ScreenShell title="My Classes & Subjects" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <Text style={styles.sectionLabel}>Classrooms</Text>
          <View style={shellStyles.card}>
            {state.data.classrooms.length === 0 ? (
              <EmptyText>No classrooms assigned yet.</EmptyText>
            ) : (
              state.data.classrooms.map((classroom) => (
                <View key={classroom.id} style={shellStyles.listRowStacked}>
                  <Text style={shellStyles.listRowPrimary}>{classroom.label}</Text>
                  <Text style={shellStyles.listRowSecondary}>
                    {state.data.courseNameById.get(classroom.course) ?? "Course"} · Capacity {classroom.capacity}
                  </Text>
                </View>
              ))
            )}
          </View>

          <Text style={styles.sectionLabel}>Subjects I teach</Text>
          <View style={shellStyles.card}>
            {state.data.assignments.length === 0 ? (
              <EmptyText>No teaching assignments yet.</EmptyText>
            ) : (
              state.data.assignments.map((assignment) => {
                const subject = state.data.subjectById.get(assignment.subject);
                const classroom = state.data.classroomById.get(assignment.classroom);
                return (
                  <View key={assignment.id} style={shellStyles.listRowStacked}>
                    <Text style={shellStyles.listRowPrimary}>{subject?.name ?? "Subject"}</Text>
                    <Text style={shellStyles.listRowSecondary}>{classroom?.label ?? "Classroom"}</Text>
                  </View>
                );
              })
            )}
          </View>
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 4,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
});
