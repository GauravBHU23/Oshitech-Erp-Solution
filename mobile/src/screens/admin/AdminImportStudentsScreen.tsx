import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors } from "../../theme/colors";
import { ApiError, ImportPreviewResult, importStudentsFile } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function noop() {
  return null;
}

export default function AdminImportStudentsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(noop);
  const [fileName, setFileName] = useState("");
  const [fileUri, setFileUri] = useState("");
  const [mimeType, setMimeType] = useState("");
  const [preview, setPreview] = useState<ImportPreviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [committed, setCommitted] = useState<ImportPreviewResult | null>(null);

  const pickFile = async () => {
    setError("");
    setPreview(null);
    setCommitted(null);
    const result = await DocumentPicker.getDocumentAsync({
      type: [
        "text/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      ],
      copyToCacheDirectory: true,
    });
    if (result.canceled || !result.assets?.[0]) return;
    const asset = result.assets[0];
    setFileName(asset.name);
    setFileUri(asset.uri);
    setMimeType(asset.mimeType || "application/octet-stream");
  };

  const runPreview = async () => {
    if (!fileUri) {
      setError("Pick a CSV or Excel file first.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      setPreview(await importStudentsFile(fileUri, fileName, mimeType, true));
    } catch (err) {
      setError(err instanceof ApiError ? "Could not read that file. Check the format." : "Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  const confirmImport = async () => {
    if (!fileUri) return;
    setError("");
    setBusy(true);
    try {
      setCommitted(await importStudentsFile(fileUri, fileName, mimeType, false));
    } catch (err) {
      setError(err instanceof ApiError ? "Could not start the import." : "Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenShell title="Import Students" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>Bulk import from file</Text>
        <Text style={styles.hint}>Pick a CSV or Excel file with student rows, preview it, then confirm to create accounts.</Text>

        <Pressable style={styles.pickButton} onPress={() => void pickFile()}>
          <Text style={styles.pickButtonText}>{fileName || "Choose file"}</Text>
        </Pressable>

        {error ? <Text style={styles.formError}>{error}</Text> : null}

        <Pressable style={[styles.submitButton, (busy || !fileUri) && styles.submitButtonDisabled]} disabled={busy || !fileUri} onPress={() => void runPreview()}>
          <Text style={styles.submitButtonText}>{busy ? "Checking…" : "Preview import"}</Text>
        </Pressable>
      </View>

      {preview && !committed && (
        <View style={shellStyles.card}>
          <View style={shellStyles.listRowHeader}>
            <Text style={shellStyles.listRowPrimary}>Preview</Text>
            <Pill label={`${preview.valid}/${preview.total} valid`} tone={preview.invalid === 0 ? "good" : "bad"} />
          </View>
          {preview.detail ? <Text style={styles.formError}>{preview.detail}</Text> : null}

          {preview.preview.length === 0 && <EmptyText>No valid rows found.</EmptyText>}
          {preview.preview.slice(0, 20).map((row) => (
            <Text key={row.row} style={shellStyles.listRowSecondary}>
              Row {row.row}: {row.name} · {row.admission_no} · Class {row.class_level}{row.section}
            </Text>
          ))}

          {preview.errors.length > 0 && (
            <>
              <Text style={styles.subLabel}>Errors</Text>
              {preview.errors.map((err) => (
                <Text key={err.row} style={styles.errorRow}>
                  Row {err.row} ({err.name || err.admission_no}): {JSON.stringify(err.errors)}
                </Text>
              ))}
            </>
          )}

          <Pressable
            style={[styles.submitButton, (busy || preview.invalid > 0) && styles.submitButtonDisabled]}
            disabled={busy || preview.invalid > 0}
            onPress={() => void confirmImport()}
          >
            <Text style={styles.submitButtonText}>{busy ? "Starting…" : "Confirm import"}</Text>
          </Pressable>
        </View>
      )}

      {committed && (
        <View style={shellStyles.card}>
          <Text style={styles.formLabel}>Import started</Text>
          <Text style={shellStyles.listRowSecondary}>{committed.detail ?? `${committed.valid} student account(s) are being created in the background.`}</Text>
          {committed.job && (
            <Text style={shellStyles.listRowSecondary}>
              Job {committed.job.id.slice(0, 8)} · {committed.job.status} · {committed.job.done}/{committed.job.total}
            </Text>
          )}
        </View>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  subLabel: { fontSize: 12, fontWeight: "600", color: colors.textMuted, marginTop: 10, marginBottom: 6 },
  hint: { fontSize: 11, color: colors.textMuted, marginBottom: 12 },
  pickButton: { borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingVertical: 12, paddingHorizontal: 14, backgroundColor: colors.background, marginBottom: 10 },
  pickButtonText: { fontSize: 13, color: colors.text, fontWeight: "600" },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  errorRow: { fontSize: 11, color: colors.danger, marginBottom: 2 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center", marginTop: 4 },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
