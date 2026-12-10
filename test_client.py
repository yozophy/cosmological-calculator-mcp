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

            resources = await session.list_resources()
            print("Resources aktif:", [str(r.uri) for r in resources.resources])

            prompts = await session.list_prompts()
            print("Prompts aktif:", [p.name for p in prompts.prompts])

            res_models = await session.read_resource("cosmology://models")
            print("\n--- Resource cosmology://models ---")
            print(res_models.contents[0].text)

            calls = [
                ("hitung_jarak_kosmologi", {"z": 1.5}),
                ("hitung_waktu_kosmologi", {"z": 1.5}),
                ("bandingkan_hubble_tension", {"z": 1.5}),
                (
                    "cari_redshift_dari_jarak",
                    {"nilai": 11192.9948, "jenis_besaran": "luminosity_distance"},
                ),
                ("hitung_skala_dan_volume", {"z": 1.5}),
                ("hitung_parameter_densitas", {"z": 1.5}),
            ]

            for nama_tool, args in calls:
                res = await session.call_tool(nama_tool, args)
                print(f"\n--- {nama_tool} (is_error: {res.is_error}) ---")
                print(res.content[0].text)

            err_res = await session.call_tool("hitung_jarak_kosmologi", {"z": -0.5})
            print(f"\n--- hitung_jarak_kosmologi z=-0.5 (is_error: {err_res.is_error}) ---")
            print(err_res.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
