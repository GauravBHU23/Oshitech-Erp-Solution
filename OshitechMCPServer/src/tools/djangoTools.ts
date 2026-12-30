import type { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";

import { djangoService } from "../services/djangoService.ts";
import { buildToolNames, registerBackendTools } from "./registerBackendTools.ts";

export const DJANGO_TOOL_NAMES = buildToolNames("django");

export function registerDjangoTools(server: McpServer): void {
  registerBackendTools(server, "django", djangoService, "Django :8000");
}
