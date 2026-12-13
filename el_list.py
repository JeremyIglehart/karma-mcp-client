"""List all tools (follow pagination) using cached tokens."""
import asyncio, json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from el_login import FileStorage, SERVER, CIMD, DIR  # noqa (el_login guards main)
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.client.auth.oauth2 import OAuthClientProvider
from mcp.shared.auth import OAuthClientMetadata

async def nope(*a): raise RuntimeError("needs re-auth")

async def main():
    meta = OAuthClientMetadata(client_name="Karma (Hermes on karma-01)",
        redirect_uris=["http://127.0.0.1:53682/callback"], grant_types=["authorization_code","refresh_token"],
        response_types=["code"], token_endpoint_auth_method="none")
    auth = OAuthClientProvider(server_url=SERVER, client_metadata=meta, storage=FileStorage(),
        redirect_handler=nope, callback_handler=nope, client_metadata_url=CIMD)
    async with streamablehttp_client(SERVER, auth=auth) as (r, w, _):
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            print("server:", init.serverInfo, "| instructions:", (init.instructions or "")[:600])
            names, cur = [], None
            while True:
                res = await s.list_tools(cursor=cur) if cur else await s.list_tools()
                names += [t.name for t in res.tools]
                cur = res.nextCursor
                if not cur: break
            print(len(names)); print([n for n in names if not n.startswith("agents_")])
asyncio.run(main())
