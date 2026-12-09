import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import WebView, { WebViewMessageEvent } from "react-native-webview";
import { TURNSTILE_SITE_KEY } from "../../api/config";

/** Mirrors frontend/src/components/TurnstileWidget.tsx but renders the real
 * Cloudflare widget inside a WebView (there is no native Turnstile SDK) and
 * bridges the resulting token back to React Native via postMessage. */
function buildHtml(siteKey: string): string {
  return `<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>
  <style>
    html, body { margin: 0; padding: 0; background: transparent; display: flex; justify-content: center; }
  </style>
</head>
<body>
  <div id="widget"></div>
  <script>
    function post(message) {
      window.ReactNativeWebView.postMessage(JSON.stringify(message));
    }
    function renderWidget() {
      if (!window.turnstile) { setTimeout(renderWidget, 100); return; }
      window.turnstile.render('#widget', {
        sitekey: "${siteKey}",
        callback: function (token) { post({ type: 'token', token: token }); },
        'expired-callback': function () { post({ type: 'expired' }); },
        'error-callback': function (code) { post({ type: 'error', code: code }); return true; },
      });
    }
    renderWidget();
  </script>
</body>
</html>`;
}

interface TurnstileWidgetProps {
  onChange: (token: string) => void;
  reloadKey?: number;
}

export default function TurnstileWidget({ onChange, reloadKey = 0 }: TurnstileWidgetProps) {
  const [error, setError] = useState("");

  if (!TURNSTILE_SITE_KEY) {
    return (
      <View style={styles.container}>
        <Text style={styles.errorText}>Security check is unavailable. Please contact the school administrator.</Text>
      </View>
    );
  }

  const handleMessage = (event: WebViewMessageEvent) => {
    try {
      const message = JSON.parse(event.nativeEvent.data) as { type: string; token?: string; code?: string };
      if (message.type === "token" && message.token) {
        setError("");
        onChange(message.token);
      } else if (message.type === "expired") {
        setError("Verification expired. Please try again.");
        onChange("");
      } else if (message.type === "error") {
        setError(`Cloudflare verification failed${message.code ? ` (code ${message.code})` : ""}. Check your network and try again.`);
        onChange("");
      }
    } catch {
      // ignore malformed bridge messages
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>Security check — I'm not a robot</Text>
      <View style={styles.webviewWrapper}>
        <WebView
          key={reloadKey}
          source={{ html: buildHtml(TURNSTILE_SITE_KEY) }}
          onMessage={handleMessage}
          style={styles.webview}
          scrollEnabled={false}
          javaScriptEnabled
        />
      </View>
      {error ? <Text style={styles.errorText}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginVertical: 8 },
  label: { fontSize: 12, fontWeight: "600", color: "#1e293b", marginBottom: 6 },
  webviewWrapper: { height: 70, width: "100%", overflow: "hidden" },
  webview: { backgroundColor: "transparent" },
  errorText: { marginTop: 4, fontSize: 11, fontWeight: "500", color: "#dc2626" },
});
