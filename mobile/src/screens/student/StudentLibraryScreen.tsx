import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchLibraryBooks, fetchLibraryLoans } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

/** /api/v1/library-loans/ auto-scopes a student caller to their own loans
 * server-side (_scope_loan), so this is the same call Admin/Teacher use. */
async function load() {
  const [books, loans] = await Promise.all([fetchLibraryBooks(), fetchLibraryLoans()]);
  return { books, loans };
}

export default function StudentLibraryScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);

  return (
    <ScreenShell title="Library" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <Text style={styles.sectionLabel}>My loans</Text>
          <View style={shellStyles.card}>
            {state.data.loans.length === 0 ? (
              <EmptyText>You have no library loans.</EmptyText>
            ) : (
              state.data.loans.map((loan) => (
                <View key={loan.id} style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{loan.book_title}</Text>
                    <Pill label={loan.is_open ? "On loan" : "Returned"} tone={loan.is_open ? "neutral" : "good"} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>
                    Due {loan.due_on}
                    {loan.returned_on ? ` · Returned ${loan.returned_on}` : ""}
                    {Number(loan.fine_amount) > 0 ? ` · Fine ₹${loan.fine_amount}` : ""}
                  </Text>
                </View>
              ))
            )}
          </View>

          <Text style={styles.sectionLabel}>Catalog</Text>
          <View style={shellStyles.card}>
            {state.data.books.length === 0 ? (
              <EmptyText>No books in the catalog yet.</EmptyText>
            ) : (
              state.data.books.map((book) => (
                <View key={book.id} style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{book.title}</Text>
                    <Pill label={`${book.available_copies}/${book.total_copies}`} tone={book.available_copies > 0 ? "good" : "bad"} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>{book.author || "Unknown author"}</Text>
                </View>
              ))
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
