"""Headless OAuth (CIMD) login + tool listing for the ElevenLabs hosted MCP.

Flow: prints the authorize URL to ~/.hermes/mcp-tokens/elevenlabs-cimd/AUTH_URL,
then waits for Will's pasted redirect URL in .../PASTE (written by Karma).
Tokens persist in tokens.json; client info in client.json.
"""
import asyncio, json, sys, time
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.client.auth.oauth2 import OAuthClientProvider
from mcp.shared.auth import OAuthClientMetadata, OAuthToken, OAuthClientInformationFull

CIMD = "https://jeremyiglehart.github.io/karma-mcp-client/client.json"
SERVER = "https://api.elevenlabs.io/v1/mcp"
DIR = Path.home() / ".hermes/mcp-tokens/elevenlabs-cimd"; DIR.mkdir(parents=True, exist_ok=True)

# ONE token file, shared with Hermes's native MCP client (refresh tokens ROTATE:
# two copies = whoever refreshes second gets invalid_grant. Dec 13 2026, 04:20 incident).
TOKENS = Path.home() / ".hermes/mcp-tokens/elevenlabs.json"

class FileStorage:
    async def get_tokens(self):
        return OAuthToken.model_validate_json(TOKENS.read_text()) if TOKENS.exists() else None
    async def set_tokens(self, t):
        tmp = TOKENS.with_suffix(".tmp"); tmp.write_text(t.model_dump_json(exclude_none=True)); tmp.chmod(0o600)
        tmp.replace(TOKENS)
    async def get_client_info(self):
        p = DIR / "client.json"
        return OAuthClientInformationFull.model_validate_json(p.read_text()) if p.exists() else None
    async def set_client_info(self, c):
        (DIR / "client.json").write_text(c.model_dump_json())

async def redirect(url: str):
    (DIR / "AUTH_URL").write_text(url)
    print("AUTH_URL written", flush=True)

async def callback():
    paste = DIR / "PASTE"
    for _ in range(1800):
        if paste.exists():
            q = parse_qs(urlparse(paste.read_text().strip()).query)
            paste.unlink()
            return q["code"][0], q.get("state", [None])[0]
        await asyncio.sleep(1)
    raise TimeoutError("no paste")

async def main():
    meta = OAuthClientMetadata(
        client_name="Karma (Hermes on karma-01)",
        redirect_uris=["http://127.0.0.1:53682/callback"],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"], token_endpoint_auth_method="none")
    auth = OAuthClientProvider(server_url=SERVER, client_metadata=meta, storage=FileStorage(),
                               redirect_handler=redirect, callback_handler=callback,
                               timeout=1800, client_metadata_url=CIMD)
    async with streamablehttp_client(SERVER, auth=auth) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            out = [{"name": t.name, "desc": (t.description or "")[:160]} for t in tools.tools]
            (DIR / "TOOLS.json").write_text(json.dumps(out, indent=1))
            print("CONNECTED", len(out), "tools", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
