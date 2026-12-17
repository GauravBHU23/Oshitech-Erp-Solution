import { useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { ApiError, changePassword } from "../../api/client";
import { colors, gradients } from "../../theme/colors";

export default function ChangePasswordScreen() {
  const navigation = useNavigation();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const submit = async () => {
    setError("");
    setNotice("");
    if (newPassword !== confirmPassword) {
      setError("The new passwords do not match.");
      return;
    }
    if (newPassword.length < 10) {
      setError("New password must be at least 10 characters.");
      return;
    }
    setBusy(true);
    try {
      const response = await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setNotice(response.detail);
    } catch (err) {
      if (err instanceof ApiError) {
        const body = err.body as Record<string, unknown> | string | null;
        if (typeof body === "string") {
          setError(body);
        } else if (body && typeof body === "object") {
          const firstKey = Object.keys(body)[0];
          const value = firstKey ? body[firstKey] : undefined;
          setError(Array.isArray(value) ? String(value[0]) : typeof body.detail === "string" ? body.detail : "Unable to update your password.");
        } else {
          setError("Unable to update your password.");
        }
      } else {
        setError("Could not reach the server. Check your connection.");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <Pressable style={styles.backButton} onPress={() => navigation.goBack()} hitSlop={10}>
          <Ionicons name="arrow-back" size={20} color="#ffffff" />
        </Pressable>
        <View style={styles.heroIconWrap}>
          <Ionicons name="key" size={22} color="#ffffff" />
        </View>
        <Text style={styles.title}>Change password</Text>
        <Text style={styles.subtitle}>Enter your current password to set a new one.</Text>
      </LinearGradient>

      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
          <View style={styles.formCard}>
            <Text style={styles.label}>Current password</Text>
            <TextInput style={styles.input} value={currentPassword} onChangeText={setCurrentPassword} secureTextEntry autoCapitalize="none" autoComplete="current-password" />

            <Text style={styles.label}>New password</Text>
            <TextInput style={styles.input} value={newPassword} onChangeText={setNewPassword} secureTextEntry autoCapitalize="none" autoComplete="new-password" />
            <Text style={styles.hint}>At least 10 characters; avoid common passwords.</Text>

            <Text style={styles.label}>Confirm new password</Text>
            <TextInput style={styles.input} value={confirmPassword} onChangeText={setConfirmPassword} secureTextEntry autoCapitalize="none" autoComplete="new-password" />

            {error ? (
              <View style={styles.errorBox}>
                <Ionicons name="alert-circle" size={16} color={colors.danger} />
                <Text style={styles.errorBoxText}>{error}</Text>
              </View>
            ) : null}
            {notice ? (
              <View style={styles.infoBox}>
                <Ionicons name="checkmark-circle" size={16} color={colors.success} />
                <Text style={styles.infoBoxText}>{notice}</Text>
              </View>
            ) : null}

            <Text style={styles.disclaimer}>All your other signed-in sessions will be signed out immediately.</Text>

            <Pressable
              style={[styles.submitButton, (busy || !currentPassword || !newPassword || !confirmPassword) && styles.submitButtonDisabled]}
              onPress={() => void submit()}
              disabled={busy || !currentPassword || !newPassword || !confirmPassword}
            >
              {busy ? <ActivityIndicator color={colors.primaryText} /> : <Text style={styles.submitButtonText}>Update my password</Text>}
            </Pressable>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  hero: {
    paddingTop: 20,
    paddingBottom: 28,
    paddingHorizontal: 24,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 16,
  },
  heroIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 12,
  },
  title: { fontSize: 22, fontWeight: "800", color: "#ffffff" },
  subtitle: { marginTop: 6, fontSize: 13, color: "rgba(255,255,255,0.85)", lineHeight: 18 },
  scrollContent: { padding: 20, paddingBottom: 48 },
  formCard: {
    backgroundColor: colors.surface,
    borderRadius: 20,
    padding: 20,
    marginTop: -20,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.1,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 6 },
    elevation: 3,
  },
  label: { marginBottom: 6, fontSize: 13, fontWeight: "600", color: colors.text },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 14,
  },
  hint: { marginTop: -8, marginBottom: 14, fontSize: 11, color: colors.textMuted, lineHeight: 16 },
  errorBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 14,
  },
  errorBoxText: { flex: 1, fontSize: 13, color: colors.danger },
  infoBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.successBg,
    backgroundColor: colors.successBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 14,
  },
  infoBoxText: { flex: 1, fontSize: 13, color: colors.success, fontWeight: "600" },
  disclaimer: { fontSize: 11, color: colors.textMuted, lineHeight: 16, marginBottom: 16 },
  submitButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 15,
    alignItems: "center",
    justifyContent: "center",
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  submitButtonDisabled: { opacity: 0.6, shadowOpacity: 0 },
  submitButtonText: { color: colors.primaryText, fontSize: 15, fontWeight: "700" },
});
