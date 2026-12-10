import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_PATH = Path(__file__).resolve().parent / "cosmology_server.py"


async def main() -> None:
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER_PATH)])
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Tools aktif:", [t.name for t in tools.tools])

            for nama_tool in [
                "hitung_jarak_kosmologi",
                "hitung_waktu_kosmologi",
                "bandingkan_hubble_tension",
            ]:
                res = await session.call_tool(nama_tool, {"z": 1.5})
                print(f"\n--- {nama_tool} (is_error: {res.is_error}) ---")
                print(res.content[0].text)

            err_res = await session.call_tool("hitung_jarak_kosmologi", {"z": -0.5})
            print(f"\n--- hitung_jarak_kosmologi z=-0.5 (is_error: {err_res.is_error}) ---")
            print(err_res.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
