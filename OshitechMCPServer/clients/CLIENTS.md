# AI Client Connection Guide — Oshitech MCP Server

Oshitech MCP Server exposes **292 tools (146 Django + 146 FastAPI, exact 1:1 parity)** over both **Streamable HTTP (`:8100/mcp`)** and **stdio**.

## 1. Claude Desktop (stdio mode)
Copy the snippet from `claude_desktop_config.json` into:
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`

Replace `REPLACE_WITH_YOUR_JWT_ACCESS_TOKEN` with a valid ERP JWT access token (or leave blank and call `django_get_login_captcha` + `django_login` when running interactively).

## 2. Cursor / Windsurf / VS Code MCP (Streamable HTTP)
Start the server (`npm start`) and merge `cursor_mcp.json` into your MCP client config pointing to:
```
http://127.0.0.1:8100/mcp
```

## 3. ChatGPT / Remote MCP Clients
Remote clients require a public HTTPS URL forwarding to Port `8100`:
1. Set a strong `MCP_API_KEY` in `.env`.
2. Expose `http://127.0.0.1:8100` through your reverse proxy / HTTPS tunnel (Nginx, Cloudflare Tunnel, etc.).
3. Configure the client with:
   - **MCP URL:** `https://<your-domain>/mcp`
   - **Headers:** `X-MCP-API-Key: <your-mcp-api-key>` and `Authorization: Bearer <erp-jwt-token>`

## 4. MCP Inspector (Quick GUI Debug)
```powershell
npx @modelcontextprotocol/inspector http://127.0.0.1:8100/mcp
```
