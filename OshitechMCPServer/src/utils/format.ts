import { BackendApiError } from "../services/httpClient.ts";
import { redactSensitiveData } from "../security/redact.ts";

export interface McpToolTextResult {
  [key: string]: unknown;
  content: Array<{ type: "text"; text: string }>;
  isError?: boolean;
}

export function formatSuccess(service: "django" | "fastapi", data: unknown): McpToolTextResult {
  const redacted = redactSensitiveData(data, { strictUi: false });
  const payload =
    typeof redacted === "string"
      ? redacted
      : JSON.stringify(
          {
            service,
            data: redacted,
          },
          null,
          2,
        );

  return {
    content: [{ type: "text", text: payload }],
  };
}

export function formatError(service: "django" | "fastapi", error: unknown): McpToolTextResult {
  if (error instanceof BackendApiError) {
    return {
      isError: true,
      content: [
        {
          type: "text",
          text: JSON.stringify(
            {
              service,
              error: redactSensitiveData(error.message, { strictUi: true }),
              status: error.status,
              endpoint: error.endpoint,
              details: redactSensitiveData(error.details, { strictUi: true }),
            },
            null,
            2,
          ),
        },
      ],
    };
  }

  const message = error instanceof Error ? error.message : String(error);
  return {
    isError: true,
    content: [
      {
        type: "text",
        text: JSON.stringify({ service, error: redactSensitiveData(message, { strictUi: true }) }, null, 2),
      },
    ],
  };
}
