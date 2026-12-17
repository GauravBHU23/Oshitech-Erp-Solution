import { ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { colors } from "../../theme/colors";
import { ApiError } from "../../api/client";

type LoadState<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

/** Keep the loader stable until its filters change. */
export function useScreenData<T>(loader: () => Promise<T>) {
  const [result, setResult] = useState<{ loader: typeof loader; state: LoadState<T> } | null>(null);
  const state: LoadState<T> = result?.loader === loader ? result.state : { status: "loading" };
  const [refreshing, setRefreshing] = useState(false);

  // Only the latest load may publish results after a filter change or refresh.
  const request = useRef({ id: 0 });
  const load = useCallback(() => {
    const id = ++request.current.id;
    return Promise.resolve().then(loader).then((data) => {
      if (id === request.current.id) setResult({ loader, state: { status: "ready", data } });
    }).catch((err) => {
      if (id !== request.current.id) return;
      const message = err instanceof ApiError ? "Could not load this. Please try again." : "Check your connection and try again.";
      setResult({ loader, state: { status: "error", message } });
    });
  }, [loader]);

  useEffect(() => {
    const pending = request.current;
    void load();
    return () => { pending.id++; };
  }, [load]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }, [load]);

  return { state, refreshing, onRefresh, reload: load };
}

export function ScreenShell({
  title, state, refreshing, onRefresh, children,
}: {
  title: string;
  state: LoadState<unknown>;
  refreshing: boolean;
  onRefresh: () => void;
  children: ReactNode;
}) {
  const navigation = useNavigation();

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <View style={styles.topRow}>
        <Pressable style={styles.backButton} onPress={() => navigation.goBack()} hitSlop={12}>
          <Ionicons name="chevron-back" size={20} color={colors.primary} />
        </Pressable>
        <Text style={styles.title} numberOfLines={1}>{title}</Text>
        <View style={styles.backLinkSpacer} />
      </View>

      {state.status === "loading" ? (
        <View style={styles.centered}>
          <ActivityIndicator color={colors.primary} />
        </View>
      ) : state.status === "error" ? (
        <View style={styles.centered}>
          <View style={styles.errorIconWrap}>
            <Ionicons name="cloud-offline-outline" size={26} color={colors.danger} />
          </View>
          <Text style={styles.errorText}>{state.message}</Text>
          <Pressable style={styles.retryButton} onPress={onRefresh}>
            <Text style={styles.retryButtonText}>Retry</Text>
          </Pressable>
        </View>
      ) : (
        <ScrollView
          contentContainerStyle={styles.scrollContent}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
        >
          {children}
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

export function EmptyText({ children }: { children: ReactNode }) {
  return <Text style={styles.emptyText}>{children}</Text>;
}

export function Pill({ label, tone = "neutral" }: { label: string; tone?: "good" | "bad" | "neutral" }) {
  const toneStyle = tone === "good" ? styles.pillGood : tone === "bad" ? styles.pillBad : styles.pillNeutral;
  return (
    <View style={[styles.pill, toneStyle]}>
      <Text style={styles.pillText}>{label}</Text>
    </View>
  );
}

export const shellStyles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    marginBottom: 14,
    gap: 10,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  listRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listRowStacked: { gap: 4 },
  listRowHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listRowPrimary: { fontSize: 14, fontWeight: "700", color: colors.text },
  listRowSecondary: { fontSize: 12, color: colors.textMuted },
  listRowDescription: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
});

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  topRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 12,
    paddingTop: 8,
    paddingBottom: 12,
    gap: 8,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
  },
  backLinkSpacer: { minWidth: 36 },
  title: { flex: 1, fontSize: 17, fontWeight: "800", color: colors.text, textAlign: "center" },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, gap: 16 },
  errorIconWrap: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: colors.dangerBg,
    alignItems: "center",
    justifyContent: "center",
  },
  errorText: { fontSize: 14, color: colors.textMuted, textAlign: "center" },
  retryButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 12,
    paddingHorizontal: 24,
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  retryButtonText: { color: colors.primaryText, fontWeight: "700" },
  scrollContent: { padding: 16, paddingBottom: 48 },
  emptyText: { fontSize: 13, color: colors.textMuted },
  pill: { borderRadius: 20, paddingVertical: 4, paddingHorizontal: 11 },
  pillGood: { backgroundColor: "#dcfce7" },
  pillBad: { backgroundColor: colors.dangerBg },
  pillNeutral: { backgroundColor: colors.infoBg },
  pillText: { fontSize: 11, fontWeight: "700", color: colors.text, textTransform: "capitalize" },
});
