import { useCallback, useEffect, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { SvgXml } from "react-native-svg";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ApiError, fetchCaptcha } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { PortalInfo } from "../../auth/portals";
import { AuthStackParamList } from "../../navigation/types";
import { colors, gradients } from "../../theme/colors";
import TurnstileWidget from "./TurnstileWidget";

interface CaptchaChallenge {
  id: string;
  svg: string;
}

export default function LoginScreen({ portal }: { portal: PortalInfo }) {
  const { login } = useAuth();
  const navigation = useNavigation<NativeStackNavigationProp<AuthStackParamList>>();
  const { width } = useWindowDimensions();
  const contentMaxWidth = Math.min(width, 480);
  const captchaBoxWidth = width < 360 ? 110 : 140;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaChallenge, setCaptchaChallenge] = useState<CaptchaChallenge | null>(null);
  const [captchaLoading, setCaptchaLoading] = useState(true);
  const [authenticatorCode, setAuthenticatorCode] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [turnstileKey, setTurnstileKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const [captchaRequest, setCaptchaRequest] = useState(0);
  const refreshCaptcha = useCallback(() => {
    setCaptchaLoading(true);
    setCaptchaAnswer("");
    setCaptchaChallenge(null);
    setCaptchaRequest((id) => id + 1);
  }, []);

  useEffect(() => {
    let active = true;
    void fetchCaptcha().then((challenge) => {
      if (active && challenge?.id && challenge?.svg) setCaptchaChallenge(challenge);
    }).catch(() => {
      if (active) setCaptchaChallenge(null);
    }).finally(() => {
      if (active) setCaptchaLoading(false);
    });
    return () => { active = false; };
  }, [captchaRequest]);

  const submit = useCallback(async () => {
    setError("");
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    if (!captchaChallenge || captchaAnswer.trim().length !== 5) {
      setError("Enter the five character security code.");
      return;
    }
    if (!turnstileToken) {
      setError("Please complete the security check.");
      return;
    }
    setBusy(true);
    try {
      await login({
        email: email.trim(),
        password,
        captchaId: captchaChallenge.id,
        captcha: captchaAnswer.trim(),
        turnstileToken,
        portalRole: portal.role,
        authenticatorCode: authenticatorCode.trim() || undefined,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        const body = err.body as Record<string, unknown> | string | null;
        const detail = typeof body === "string" ? body : body?.detail ?? body?.captcha ?? body?.[Object.keys(body ?? {})[0] ?? ""];
        const message = Array.isArray(detail) ? detail[0] : detail;
        setError(typeof message === "string" ? message : "Sign in failed. Please try again.");
      } else {
        setError("Could not reach the server. Check your connection and try again.");
      }
      setTurnstileToken("");
      setTurnstileKey((key) => key + 1);
      void refreshCaptcha();
    } finally {
      setBusy(false);
    }
  }, [captchaChallenge, captchaAnswer, turnstileToken, email, password, portal.role, authenticatorCode, login, refreshCaptcha]);

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <Pressable style={styles.backButton} onPress={() => navigation.goBack()} hitSlop={10}>
          <Ionicons name="arrow-back" size={20} color="#ffffff" />
        </Pressable>
        <View style={styles.heroIconWrap}>
          <Ionicons name="lock-closed" size={22} color="#ffffff" />
        </View>
        <Text style={styles.title}>{portal.title}</Text>
        <Text style={styles.subtitle}>Sign in with the account created for you by your school.</Text>
      </LinearGradient>
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        <View style={[styles.container, { maxWidth: contentMaxWidth, width: "100%" }]}>
        <View style={styles.formCard}>
        <Text style={styles.label}>Email address</Text>
        <TextInput
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          placeholder={portal.emailPlaceholder}
          placeholderTextColor={colors.textMuted}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
        />

        <Text style={styles.label}>Password</Text>
        <TextInput
          style={styles.input}
          value={password}
          onChangeText={setPassword}
          placeholder="Enter your password"
          placeholderTextColor={colors.textMuted}
          secureTextEntry
          autoCapitalize="none"
          autoComplete="password"
        />

        <Text style={styles.label}>Security check</Text>
        <View style={styles.captchaRow}>
          <View style={[styles.captchaBox, { width: captchaBoxWidth }]}>
            {captchaChallenge ? (
              <SvgXml xml={captchaChallenge.svg} width="100%" height="100%" />
            ) : (
              <Text style={styles.captchaPlaceholder}>{captchaLoading ? "Loading check…" : "Check unavailable"}</Text>
            )}
          </View>
          <Pressable accessibilityLabel="Refresh security code" accessibilityRole="button" style={styles.refreshButton} onPress={() => void refreshCaptcha()} disabled={busy || captchaLoading}>
            <Ionicons name="refresh" size={18} color={colors.primary} />
          </Pressable>
          <TextInput
            style={[styles.input, styles.captchaInput]}
            value={captchaAnswer}
            onChangeText={(text) => setCaptchaAnswer(text.toUpperCase())}
            placeholder="Enter code"
            placeholderTextColor={colors.textMuted}
            maxLength={5}
            autoCapitalize="characters"
            autoCorrect={false}
          />
        </View>
        {!captchaLoading && !captchaChallenge ? (
          <Pressable accessibilityRole="button" onPress={() => void refreshCaptcha()} disabled={busy}>
            <Text style={[styles.hint, { color: colors.danger }]}>Could not load the security code. Check your connection and tap to retry.</Text>
          </Pressable>
        ) : (
          <Text style={styles.hint}>Enter the five characters shown. The check expires after a few minutes.</Text>
        )}

        {portal.requiresAuthenticatorCode && (
          <>
            <Text style={styles.label}>Authenticator or recovery code</Text>
            <TextInput
              style={styles.input}
              value={authenticatorCode}
              onChangeText={setAuthenticatorCode}
              maxLength={16}
              autoCapitalize="characters"
              autoComplete="one-time-code"
            />
            <Text style={styles.hint}>Enter a code if you enabled two-factor authentication.</Text>
          </>
        )}

        <TurnstileWidget key={turnstileKey} onChange={setTurnstileToken} />

        {error ? (
          <View style={styles.errorBox}>
            <Ionicons name="alert-circle" size={16} color={colors.danger} />
            <Text style={styles.errorBoxText}>{error}</Text>
          </View>
        ) : null}

        <Pressable
          style={[styles.submitButton, (busy || captchaLoading || !captchaChallenge) && styles.submitButtonDisabled]}
          onPress={() => void submit()}
          disabled={busy || captchaLoading || !captchaChallenge}
        >
          {busy ? (
            <ActivityIndicator color={colors.primaryText} />
          ) : (
            <Text style={styles.submitButtonText}>Sign in to {portal.title.toLowerCase()}</Text>
          )}
        </Pressable>

        {(portal.role === "student" || portal.role === "teacher") && (
          <Pressable
            style={styles.registerLink}
            onPress={() => navigation.navigate("Register", { role: portal.role as "student" | "teacher" })}
          >
            <Text style={styles.registerLinkText}>New here? Register for a {portal.role} account</Text>
          </Pressable>
        )}
        </View>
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
  scrollContent: { flexGrow: 1, alignItems: "center", padding: 20, paddingBottom: 48 },
  container: { alignSelf: "center", width: "100%", marginTop: -20 },
  title: { fontSize: 22, fontWeight: "800", color: "#ffffff" },
  subtitle: { marginTop: 6, fontSize: 13, color: "rgba(255,255,255,0.85)", lineHeight: 18 },
  formCard: {
    backgroundColor: colors.surface,
    borderRadius: 20,
    padding: 20,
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
    marginBottom: 16,
  },
  captchaRow: { flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 4 },
  captchaBox: {
    height: 52,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.infoBorder,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  captchaPlaceholder: { fontSize: 11, color: colors.textMuted },
  refreshButton: {
    width: 40,
    height: 40,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.background,
    alignItems: "center",
    justifyContent: "center",
  },
  captchaInput: { flex: 1, marginBottom: 0, textTransform: "uppercase" },
  hint: { marginTop: 6, marginBottom: 16, fontSize: 11, color: colors.textMuted, lineHeight: 16 },
  errorBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 16,
  },
  errorBoxText: { flex: 1, fontSize: 13, color: colors.danger },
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
  registerLink: { marginTop: 18, alignItems: "center" },
  registerLinkText: { fontSize: 13, color: colors.primary, fontWeight: "600" },
});
