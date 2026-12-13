"""Call any ElevenLabs MCP tool with cached CIMD tokens.
usage: el_call.py <tool> '<json args>'   |   el_call.py --schema <tool>
"""
import asyncio, json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from el_login import FileStorage, SERVER, CIMD
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.client.auth.oauth2 import OAuthClientProvider
from mcp.shared.auth import OAuthClientMetadata

async def nope(*a): raise RuntimeError("needs re-auth: run el_login.py")

def provider():
    meta = OAuthClientMetadata(client_name="Karma (Hermes on karma-01)",
        redirect_uris=["http://127.0.0.1:53682/callback"], grant_types=["authorization_code", "refresh_token"],
        response_types=["code"], token_endpoint_auth_method="none")
    return OAuthClientProvider(server_url=SERVER, client_metadata=meta, storage=FileStorage(),
        redirect_handler=nope, callback_handler=nope, client_metadata_url=CIMD)

async def all_tools(s):
    out, cur = [], None
    while True:
        res = await s.list_tools(cursor=cur) if cur else await s.list_tools()
        out += res.tools; cur = res.nextCursor
        if not cur: return out

async def call(tool, args):
    async with streamablehttp_client(SERVER, auth=provider()) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            if tool == "--schema":
                t = [t for t in await all_tools(s) if t.name == args][0]
                return {"description": t.description, "inputSchema": t.inputSchema}
            res = await s.call_tool(tool, args)
            parts = []
            for c in res.content:
                parts.append(getattr(c, "text", None) or f"<{c.type}>")
            return {"isError": res.isError, "content": parts,
                    "structured": getattr(res, "structuredContent", None)}

if __name__ == "__main__":
    tool = sys.argv[1]
    arg = sys.argv[2] if len(sys.argv) > 2 else "{}"
    args = arg if tool == "--schema" else json.loads(arg)
    print(json.dumps(asyncio.run(call(tool, args)), indent=1, default=str))
