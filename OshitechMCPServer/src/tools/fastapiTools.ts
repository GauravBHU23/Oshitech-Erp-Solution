import type { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";

import { fastApiService } from "../services/fastapiService.ts";
import { buildToolNames, registerBackendTools } from "./registerBackendTools.ts";

export const FASTAPI_TOOL_NAMES = buildToolNames("fastapi");

export function registerFastApiTools(server: McpServer): void {
  registerBackendTools(server, "fastapi", fastApiService, "FastAPI :8001");
}
