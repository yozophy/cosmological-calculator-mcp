import asyncio
import json
import math
from pathlib import Path
import sys

import astropy.constants as const
from astropy.cosmology import Planck18
import astropy.units as u
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.mcpserver.exceptions import ToolError
import pytest

from cosmology_server import (
    SH0ES,
    analisis_objek_kosmologis,
    bandingkan_hubble_tension,
    cari_redshift_dari_jarak,
    daftar_model_kosmologi,
    hitung_jarak_kosmologi,
    hitung_parameter_densitas,
    hitung_skala_dan_volume,
    hitung_waktu_kosmologi,
    investigasi_hubble_tension,
    konstanta_fisika_kosmologi,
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


@pytest.mark.parametrize("model", ["Planck18", "Planck15", "WMAP9", "SH0ES"])
def test_preset_model_kosmologi(model: str):
    hasil = hitung_jarak_kosmologi(1.0, model=model)
    assert model in hasil["model"]
    assert hasil["comoving_distance_Mpc"] > 0


def test_model_tidak_dikenal_ditolak():
    with pytest.raises(ToolError):
        hitung_jarak_kosmologi(1.0, model="ModelFiktif")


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
    assert hasil["selisih_dL_Mpc"] > 0
    assert hasil["selisih_persen"] > 0


@pytest.mark.parametrize(
    ("jenis_besaran", "z_target"),
    [
        ("luminosity_distance", 1.25),
        ("comoving_distance", 2.0),
        ("distance_modulus", 0.75),
        ("lookback_time", 1.5),
    ],
)
def test_inversi_redshift_round_trip(jenis_besaran: str, z_target: float):
    """Memverifikasi solver inversi z_at_value mengembalikan redshift asli."""
    if jenis_besaran == "luminosity_distance":
        nilai = float(Planck18.luminosity_distance(z_target).to(u.Mpc).value)
    elif jenis_besaran == "comoving_distance":
        nilai = float(Planck18.comoving_distance(z_target).to(u.Mpc).value)
    elif jenis_besaran == "distance_modulus":
        nilai = float(Planck18.distmod(z_target).value)
    else:
        nilai = float(Planck18.lookback_time(z_target).to(u.Gyr).value)

    hasil = cari_redshift_dari_jarak(nilai, jenis_besaran=jenis_besaran)
    assert math.isclose(hasil["redshift_z"], z_target, rel_tol=1e-4)


def test_inversi_redshift_menolak_input_tidak_valid():
    with pytest.raises(ToolError):
        cari_redshift_dari_jarak(-10.0, jenis_besaran="luminosity_distance")

    with pytest.raises(ToolError):
        cari_redshift_dari_jarak(float("nan"), jenis_besaran="comoving_distance")

    with pytest.raises(ToolError):
        cari_redshift_dari_jarak(20.0, jenis_besaran="lookback_time")

    with pytest.raises(ToolError):
        cari_redshift_dari_jarak(100.0, jenis_besaran="besaran_salah")  # type: ignore[arg-type]


def test_skala_dan_volume_konsistensi_fisis():
    hasil_nol = hitung_skala_dan_volume(0.0)
    assert hasil_nol["skala_fisik_kpc_per_arcsec"] == 0.0
    assert hasil_nol["comoving_volume_Gpc3"] == 0.0

    z = 1.0
    hasil = hitung_skala_dan_volume(z)
    jarak = hitung_jarak_kosmologi(z)

    # 1 radian = 206264.806247 arcsec, 1 Mpc = 1000 kpc
    expected_kpc_arcsec = (jarak["angular_diameter_distance_Mpc"] * 1000.0) / 206264.806247
    assert math.isclose(hasil["skala_fisik_kpc_per_arcsec"], expected_kpc_arcsec, rel_tol=1e-4)
    assert math.isclose(
        hasil["skala_fisik_kpc_per_arcmin"],
        hasil["skala_fisik_kpc_per_arcsec"] * 60.0,
        rel_tol=1e-4,
    )
    assert hasil["comoving_volume_Gpc3"] > 0
    assert hasil["differential_comoving_volume_Gpc3_per_sr"] > 0


def test_parameter_densitas_flatness_dan_evolusi():
    dens_0 = hitung_parameter_densitas(0.0)
    dens_2 = hitung_parameter_densitas(2.0)
    waktu_2 = hitung_waktu_kosmologi(2.0)
    waktu_0 = hitung_waktu_kosmologi(0.0)

    # Alam semesta datar: jumlah semua parameter densitas ~ 1.0
    total_omega_2 = (
        dens_2["Omega_m_z"]
        + dens_2["Omega_de_z"]
        + dens_2["Omega_gamma_z"]
        + dens_2["Omega_nu_z"]
    )
    assert math.isclose(total_omega_2, 1.0, rel_tol=1e-3)

    # Skala kerapatan kritis: rho_c(z) / rho_c(0) == (H(z) / H_0)^2
    rasio_rho = dens_2["critical_density_g_cm3"] / dens_0["critical_density_g_cm3"]
    rasio_h2 = (waktu_2["H_z_km_s_Mpc"] / waktu_0["H_z_km_s_Mpc"]) ** 2
    assert math.isclose(rasio_rho, rasio_h2, rel_tol=1e-4)

    # Pada z=2, materi lebih mendominasi dibanding z=0
    assert dens_2["Omega_m_z"] > dens_0["Omega_m_z"]


def test_resources_models_dan_constants():
    models_payload = json.loads(daftar_model_kosmologi())
    assert models_payload["default_model"] == "Planck18"
    assert set(models_payload["models"].keys()) == {"Planck18", "Planck15", "WMAP9", "SH0ES"}
    assert math.isclose(
        models_payload["models"]["Planck18"]["H0_km_s_Mpc"],
        float(Planck18.H0.value),
        rel_tol=1e-6,
    )

    const_payload = json.loads(konstanta_fisika_kosmologi())
    assert math.isclose(
        const_payload["konstanta_astropy"]["kecepatan_cahaya_km_s"],
        float(const.c.to(u.km / u.s).value),
        rel_tol=1e-9,
    )
    assert const_payload["batas_domain_server"]["batas_rekombinasi_z"] == 1100.0


def test_prompt_templates_dan_validasi():
    teks_objek = analisis_objek_kosmologis(1.5, model="Planck18")
    assert "z = 1.5" in teks_objek
    assert "hitung_jarak_kosmologi" in teks_objek

    teks_tension = investigasi_hubble_tension(0.8)
    assert "z = 0.8" in teks_tension
    assert "bandingkan_hubble_tension" in teks_tension

    with pytest.raises(ToolError):
        analisis_objek_kosmologis(-1.0)

    with pytest.raises(ToolError):
        investigasi_hubble_tension(0.0)


def test_peringatan_batas_rekombinasi():
    hasil_jarak = hitung_jarak_kosmologi(1200.0)
    hasil_waktu = hitung_waktu_kosmologi(1200.0)
    hasil_tension = bandingkan_hubble_tension(1200.0)
    hasil_skala = hitung_skala_dan_volume(1200.0)
    hasil_dens = hitung_parameter_densitas(1200.0)

    assert "catatan_fisis" in hasil_jarak
    assert "catatan_fisis" in hasil_waktu
    assert "catatan_fisis" in hasil_tension
    assert "catatan_fisis" in hasil_skala
    assert "catatan_fisis" in hasil_dens


@pytest.mark.parametrize("z_tidak_valid", [-0.1, -5.0, float("nan"), float("inf"), float("-inf"), 1e7])
def test_validasi_redshift_menolak_input_tidak_valid(z_tidak_valid: float):
    with pytest.raises(ToolError):
        hitung_jarak_kosmologi(z_tidak_valid)

    with pytest.raises(ToolError):
        hitung_waktu_kosmologi(z_tidak_valid)

    with pytest.raises(ToolError):
        hitung_skala_dan_volume(z_tidak_valid)

    with pytest.raises(ToolError):
        hitung_parameter_densitas(z_tidak_valid)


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
                    "cari_redshift_dari_jarak",
                    "hitung_skala_dan_volume",
                    "hitung_parameter_densitas",
                }

                resources = await session.list_resources()
                uris = {str(res.uri) for res in resources.resources}
                assert uris == {"cosmology://models", "cosmology://constants"}

                res_models = await session.read_resource("cosmology://models")
                models_data = json.loads(res_models.contents[0].text)
                assert "Planck18" in models_data["models"]

                prompts = await session.list_prompts()
                nama_prompts = {p.name for p in prompts.prompts}
                assert nama_prompts == {"analisis_objek_kosmologis", "investigasi_hubble_tension"}

                prompt_res = await session.get_prompt("investigasi_hubble_tension", {"z": "1.5"})
                assert "1.5" in prompt_res.messages[0].content.text

                ok_res = await session.call_tool("hitung_jarak_kosmologi", {"z": 1.5})
                assert ok_res.is_error is False
                payload = json.loads(ok_res.content[0].text)
                assert payload["redshift_z"] == 1.5
                assert payload["comoving_distance_Mpc"] > 0

                inv_res = await session.call_tool(
                    "cari_redshift_dari_jarak",
                    {"nilai": 11192.9948, "jenis_besaran": "luminosity_distance"},
                )
                assert inv_res.is_error is False
                inv_payload = json.loads(inv_res.content[0].text)
                assert math.isclose(inv_payload["redshift_z"], 1.5, rel_tol=1e-4)

                skala_res = await session.call_tool("hitung_skala_dan_volume", {"z": 1.0})
                assert skala_res.is_error is False

                dens_res = await session.call_tool("hitung_parameter_densitas", {"z": 1.0})
                assert dens_res.is_error is False

                err_res = await session.call_tool("hitung_jarak_kosmologi", {"z": float("nan")})
                assert err_res.is_error is True

    asyncio.run(_run())
