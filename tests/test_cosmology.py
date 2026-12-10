import asyncio
import json
import math
from pathlib import Path
import sys

from astropy.cosmology import Planck18
import astropy.units as u
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.mcpserver.exceptions import ToolError
import pytest

from cosmology_server import (
    SH0ES,
    bandingkan_hubble_tension,
    hitung_jarak_kosmologi,
    hitung_waktu_kosmologi,
)

SERVER_PATH = Path(__file__).resolve().parents[1] / "cosmology_server.py"


def test_jarak_pada_z_nol():
    hasil = hitung_jarak_kosmologi(0.0)
    assert hasil["redshift_z"] == 0.0
    assert hasil["comoving_distance_Mpc"] == 0.0
    assert hasil["luminosity_distance_Mpc"] == 0.0
    assert hasil["angular_diameter_distance_Mpc"] == 0.0
    assert "catatan_fisis" not in hasil


@pytest.mark.parametrize("z", [0.1, 0.5, 1.5, 6.0])
def test_hubungan_duality_jarak_kosmologis(z: float):
    """Memverifikasi identitas d_L = (1 + z) d_C = (1 + z)^2 d_A."""
    hasil = hitung_jarak_kosmologi(z)
    d_c = hasil["comoving_distance_Mpc"]
    d_l = hasil["luminosity_distance_Mpc"]
    d_a = hasil["angular_diameter_distance_Mpc"]

    assert d_c > 0
    assert math.isclose(d_l, (1.0 + z) * d_c, rel_tol=1e-4)
    assert math.isclose(d_l, ((1.0 + z) ** 2) * d_a, rel_tol=1e-4)


@pytest.mark.parametrize("z", [0.0, 0.5, 1.5, 10.0])
def test_konservasi_usia_dan_lookback_time(z: float):
    """Memverifikasi t(z) + t_L(z) == t(0) dan H(0) == H0."""
    t_nol = hitung_waktu_kosmologi(0.0)
    assert math.isclose(t_nol["H_z_km_s_Mpc"], float(Planck18.H0.value), rel_tol=1e-4)
    assert t_nol["lookback_time_Gyr"] == 0.0

    hasil = hitung_waktu_kosmologi(z)
    total_usia = hasil["usia_alam_semesta_Gyr"] + hasil["lookback_time_Gyr"]
    assert math.isclose(total_usia, t_nol["usia_alam_semesta_Gyr"], abs_tol=1e-3)


def test_bandingkan_hubble_tension_konsisten():
    z = 1.0
    hasil = bandingkan_hubble_tension(z)

    expected_dl_planck = Planck18.luminosity_distance(z).to(u.Mpc).value
    expected_dl_shoes = SH0ES.luminosity_distance(z).to(u.Mpc).value

    assert math.isclose(hasil["Planck18_dL_Mpc"], expected_dl_planck, rel_tol=1e-4)
    assert math.isclose(hasil["SH0ES_dL_Mpc"], expected_dl_shoes, rel_tol=1e-4)
    # H0 SH0ES lebih besar daripada Planck18 -> jarak SH0ES lebih pendek -> selisih positif
    assert hasil["selisih_dL_Mpc"] > 0
    assert hasil["selisih_persen"] > 0


def test_peringatan_batas_rekombinasi():
    hasil_jarak = hitung_jarak_kosmologi(1200.0)
    hasil_waktu = hitung_waktu_kosmologi(1200.0)
    hasil_tension = bandingkan_hubble_tension(1200.0)

    assert "catatan_fisis" in hasil_jarak
    assert "catatan_fisis" in hasil_waktu
    assert "catatan_fisis" in hasil_tension


@pytest.mark.parametrize("z_tidak_valid", [-0.1, -5.0, float("nan"), float("inf"), float("-inf"), 1e7])
def test_validasi_redshift_menolak_input_tidak_valid(z_tidak_valid: float):
    with pytest.raises(ToolError):
        hitung_jarak_kosmologi(z_tidak_valid)

    with pytest.raises(ToolError):
        hitung_waktu_kosmologi(z_tidak_valid)


@pytest.mark.parametrize("z_tidak_valid", [0.0, -0.5, float("nan"), float("inf"), 1e7])
def test_validasi_hubble_tension_menolak_z_non_positif(z_tidak_valid: float):
    with pytest.raises(ToolError):
        bandingkan_hubble_tension(z_tidak_valid)


def test_protokol_mcp_stdio_end_to_end():
    async def _run() -> None:
        server = StdioServerParameters(command=sys.executable, args=[str(SERVER_PATH)])
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools = await session.list_tools()
                nama_tools = {tool.name for tool in tools.tools}
                assert nama_tools == {
                    "hitung_jarak_kosmologi",
                    "hitung_waktu_kosmologi",
                    "bandingkan_hubble_tension",
                }

                ok_res = await session.call_tool("hitung_jarak_kosmologi", {"z": 1.5})
                assert ok_res.is_error is False
                payload = json.loads(ok_res.content[0].text)
                assert payload["redshift_z"] == 1.5
                assert payload["comoving_distance_Mpc"] > 0

                err_res = await session.call_tool("hitung_jarak_kosmologi", {"z": float("nan")})
                assert err_res.is_error is True

    asyncio.run(_run())
