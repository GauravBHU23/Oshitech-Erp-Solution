import { FlatList, Image, Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { NativeStackScreenProps } from "@react-navigation/native-stack";
import { PORTALS } from "../../auth/portals";
import { colors, gradients } from "../../theme/colors";
import { AuthStackParamList } from "../../navigation/types";
import AppFooter from "../../components/AppFooter";

type Props = NativeStackScreenProps<AuthStackParamList, "PortalSelect">;

const PORTAL_ICONS: Record<string, keyof typeof Ionicons.glyphMap> = {
  student: "school",
  parent: "people",
  teacher: "easel",
  accountant: "calculator",
  "exam-controller": "clipboard",
  "school-admin": "business",
  "super-admin": "shield-checkmark",
  "stre-admin": "ribbon",
};

export default function PortalSelectScreen({ navigation }: Props) {
  const { width } = useWindowDimensions();
  const contentMaxWidth = Math.min(width, 640);
  const numColumns = contentMaxWidth >= 480 ? 2 : 1;

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <View style={[styles.heroContent, { maxWidth: contentMaxWidth, width: "100%" }]}>
          <Image source={require("../../../assets/icon.png")} style={styles.logo} resizeMode="contain" />
          <Text style={styles.title}>Oshitech ERP</Text>
          <Text style={styles.subtitle}>Choose your portal to sign in</Text>
        </View>
      </LinearGradient>
      <FlatList
        data={PORTALS}
        key={numColumns}
        numColumns={numColumns}
        keyExtractor={(item) => item.slug}
        contentContainerStyle={[styles.list, { maxWidth: contentMaxWidth, width: "100%", alignSelf: "center" }]}
        columnWrapperStyle={numColumns > 1 ? styles.row : undefined}
        ListFooterComponent={AppFooter}
        renderItem={({ item }) => (
          <Pressable
            style={({ pressed }) => [styles.card, numColumns > 1 && styles.cardHalf, pressed && styles.cardPressed]}
            onPress={() => navigation.navigate("Login", { portalSlug: item.slug })}
          >
            <View style={styles.cardIconWrap}>
              <Ionicons name={PORTAL_ICONS[item.slug] ?? "person"} size={22} color={colors.primary} />
            </View>
            <Text style={styles.cardTitle}>{item.title}</Text>
            <Ionicons name="chevron-forward" size={18} color={colors.textMuted} style={styles.cardChevron} />
          </Pressable>
        )}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  hero: {
    paddingTop: 36,
    paddingBottom: 40,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
    alignItems: "center",
  },
  heroContent: { paddingHorizontal: 24, alignItems: "center" },
  logo: { width: 56, height: 56, borderRadius: 14, marginBottom: 14, backgroundColor: "rgba(255,255,255,0.15)" },
  title: { fontSize: 26, fontWeight: "800", color: "#ffffff", letterSpacing: 0.2 },
  subtitle: { marginTop: 6, fontSize: 13, color: "rgba(255,255,255,0.85)" },
  list: { gap: 12, paddingHorizontal: 20, paddingTop: 24, paddingBottom: 32 },
  row: { gap: 12 },
  card: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.08,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  cardPressed: { opacity: 0.85 },
  cardHalf: { flex: 1 },
  cardIconWrap: {
    width: 40,
    height: 40,
    borderRadius: 12,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    marginRight: 12,
  },
  cardTitle: { flex: 1, fontSize: 15, fontWeight: "700", color: colors.text },
  cardChevron: { marginLeft: 4 },
});
