"""Hermes command-TTS provider: Karma's voice through the ElevenLabs hosted MCP.

usage: el_tts.py <input_text_path> <output_path>   (config: tts.providers.<name>.command)
One take (generations_count=1), poll status, download the mp3. Exit non-zero on failure
so Hermes reports it instead of sending silence.
Env: EL_MODEL (default eleven_multilingual_v2), EL_VOICE (default Karma/Samantha).
"""
import asyncio, json, os, sys, time, urllib.request
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from el_call import provider, SERVER
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

VOICE = os.environ.get("EL_VOICE", "uIZsnBL0YK1S5j69bAih")
MODEL = os.environ.get("EL_MODEL", "eleven_multilingual_v2")
LOG = os.path.expanduser("~/.hermes/mcp-tokens/elevenlabs-cimd/tts_calls.jsonl")

async def main(inp, out):
    text = open(inp).read().strip()
    t0 = time.time()
    async with streamablehttp_client(SERVER, auth=provider()) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            g = (await s.call_tool("creative_generate_speech", {
                "prompt": text, "model_id": MODEL, "voice_id": VOICE,
                "generations_count": 1})).structuredContent
            if not g or not g.get("session_ids"):
                raise SystemExit(f"generate failed: {g}")
            args = {"flow_id": g["flow_id"], "session_ids": g["session_ids"]}
            for _ in range(60):
                await asyncio.sleep(float(g.get("poll_after_seconds", 2)))
                st = (await s.call_tool("creative_get_flow_run_status", args)).structuredContent or {}
                gens = st.get("generations") or []
                if gens and all(x.get("status") == "completed" for x in gens):
                    break
                if any(x.get("status") == "failed" for x in gens):
                    raise SystemExit(f"generation failed: {gens}")
            else:
                raise SystemExit("timed out waiting for generation")
    gen = gens[0]
    urllib.request.urlretrieve(gen["content_url"], out)
    with open(LOG, "a") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": MODEL,
            "chars": len(text), "secs_audio": gen.get("duration_secs"),
            "credits": (gen.get("price") or {}).get("credits"),
            "wall_s": round(time.time() - t0, 2), "gen_id": gen.get("id")}) + "\n")

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
