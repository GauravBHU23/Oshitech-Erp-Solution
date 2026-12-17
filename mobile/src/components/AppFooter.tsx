import { StyleSheet, Text, View } from "react-native";
import Constants from "expo-constants";
import { colors } from "../theme/colors";

const appVersion = Constants.expoConfig?.version ?? "1.0.0";
const copyrightYear = new Date().getFullYear();

export default function AppFooter() {
  return (
    <View style={styles.wrap}>
      <Text style={styles.text}>Oshitech ERP · v{appVersion}</Text>
      <Text style={styles.text}>© {copyrightYear} Oshitech. All rights reserved.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: "center", marginTop: 20, gap: 2 },
  text: { fontSize: 11, color: colors.textMuted, fontWeight: "500" },
});
