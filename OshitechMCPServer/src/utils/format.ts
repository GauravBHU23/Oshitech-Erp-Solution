import { BackendApiError } from "../services/httpClient.ts";

export interface McpToolTextResult {
  [key: string]: unknown;
  content: Array<{ type: "text"; text: string }>;
  isError?: boolean;
}

export function formatSuccess(service: "django" | "fastapi", data: unknown): McpToolTextResult {
  const payload =
    typeof data === "string"
      ? data
      : JSON.stringify(
          {
            service,
            data,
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
              error: error.message,
              status: error.status,
              endpoint: error.endpoint,
              details: error.details,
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
        text: JSON.stringify({ service, error: message }, null, 2),
      },
    ],
  };
}
