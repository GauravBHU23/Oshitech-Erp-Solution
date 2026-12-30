import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";

import { config } from "./config.ts";
import { DJANGO_TOOL_NAMES, registerDjangoTools } from "./tools/djangoTools.ts";
import { FASTAPI_TOOL_NAMES, registerFastApiTools } from "./tools/fastapiTools.ts";

export const SERVICE_ROUTING_MAP = {
  django: {
    label: "Django API Service",
    baseUrl: config.djangoApiUrl,
    responsibility: "Full parity: ERP CRUD, Auth, Users, Students, Fees, Attendance, Exams, Analytics, Reports, Audit, Security & STRE",
    tools: DJANGO_TOOL_NAMES,
  },
  fastapi: {
    label: "FastAPI Service",
    baseUrl: config.fastapiApiUrl,
    responsibility: "Full parity: ERP CRUD, Auth, Users, Students, Fees, Attendance, Exams, Analytics, Reports, Audit, Security & STRE",
    tools: FASTAPI_TOOL_NAMES,
  },
} as const;

export function createOshitechMcpServer(): McpServer {
  const server = new McpServer({
    name: "oshitech-mcp-server",
    version: "1.0.0",
  });

  // Register Service 1: Django API Service (Port 8000)
  registerDjangoTools(server);

  // Register Service 2: FastAPI Service (Port 8001)
  registerFastApiTools(server);

  // Expose architecture & routing info as an MCP resource
  server.resource("service-routing", "oshitech://architecture/routing", async (uri) => ({
    contents: [
      {
        uri: uri.href,
        mimeType: "application/json",
        text: JSON.stringify(
          {
            server: "oshitech-mcp-server",
            version: "1.0.0",
            port: config.port,
            services: SERVICE_ROUTING_MAP,
          },
          null,
          2,
        ),
      },
    ],
  }));

  return server;
}
