import math
from typing import Annotated

import astropy.units as u
from astropy.cosmology import FlatLambdaCDM, Planck18
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

mcp = MCPServer("Cosmology-Physics-Engine")

# Definisi model lokal berdasarkan kalibrasi tangga jarak kosmik SH0ES (Riess et al., 2022)
SH0ES = FlatLambdaCDM(
    H0=73.04 * u.km / u.s / u.Mpc,
    Om0=0.315,
    Tcmb0=2.7255 * u.K,
)

BATAS_REKOMBINASI_Z = 1100.0
BATAS_MAKSIMUM_Z = 1e6


def _validasi_redshift(z: float, *, wajib_positif: bool = False) -> float:
    """Memastikan nilai redshift z adalah bilangan riil berhingga dalam domain fisis."""
    try:
        nilai_z = float(z)
    except (TypeError, ValueError) as exc:
        raise ToolError("Nilai redshift z harus berupa angka.") from exc

    if not math.isfinite(nilai_z):
        raise ToolError("Nilai redshift z harus berhingga (bukan NaN atau tak hingga).")

    if wajib_positif and nilai_z <= 0:
        raise ToolError(
            "Gunakan redshift z lebih dari 0 untuk perbandingan ekspansi Hubble."
        )

    if not wajib_positif and nilai_z < 0:
        raise ToolError(
            "Redshift negatif (blueshift) didominasi gerak pekuliar lokal, bukan ekspansi Hubble."
        )

    if nilai_z > BATAS_MAKSIMUM_Z:
        raise ToolError(
            f"Redshift z > {BATAS_MAKSIMUM_Z:g} berada di luar rentang kalkulasi standar Lambda-CDM."
        )

    return nilai_z


def _cek_batas_rekombinasi(z: float) -> str | None:
    if z > BATAS_REKOMBINASI_Z:
        return (
            "Peringatan: z > 1100 melampaui era rekombinasi (CMB). "
            "Alam semesta bersifat opaq (plasma terionisasi), pengamatan optik standar tidak berlaku."
        )
    return None


@mcp.tool()
def hitung_jarak_kosmologi(
    z: Annotated[float, Field(description="Redshift kosmologis (harus >= 0).")],
) -> dict:
    """
    Menghitung jarak kosmologis (Comoving, Luminosity, dan Angular Diameter Distance)
    dalam satuan Megaparsec (Mpc) menggunakan model standar Lambda-CDM (Planck 2018).
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)

    d_c = Planck18.comoving_distance(nilai_z).to(u.Mpc).value
    d_l = Planck18.luminosity_distance(nilai_z).to(u.Mpc).value
    d_a = Planck18.angular_diameter_distance(nilai_z).to(u.Mpc).value

    hasil = {
        "redshift_z": nilai_z,
        "model": "Planck18 (Flat Lambda-CDM)",
        "parameter_model": {
            "H0_km_s_Mpc": float(Planck18.H0.value),
            "Om0": float(Planck18.Om0),
        },
        "comoving_distance_Mpc": float(round(d_c, 4)),
        "luminosity_distance_Mpc": float(round(d_l, 4)),
        "angular_diameter_distance_Mpc": float(round(d_a, 4)),
    }

    peringatan = _cek_batas_rekombinasi(nilai_z)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


@mcp.tool()
def hitung_waktu_kosmologi(
    z: Annotated[float, Field(description="Redshift kosmologis (harus >= 0).")],
) -> dict:
    """
    Menghitung laju ekspansi H(z) dalam km/s/Mpc, usia alam semesta pada redshift z,
    dan lookback time dalam miliar tahun (Gyr).
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)

    hz = Planck18.H(nilai_z).to(u.km / u.s / u.Mpc).value
    age = Planck18.age(nilai_z).to(u.Gyr).value
    lookback = Planck18.lookback_time(nilai_z).to(u.Gyr).value

    hasil = {
        "redshift_z": nilai_z,
        "H_z_km_s_Mpc": float(round(hz, 4)),
        "usia_alam_semesta_Gyr": float(round(age, 4)),
        "lookback_time_Gyr": float(round(lookback, 4)),
    }

    peringatan = _cek_batas_rekombinasi(nilai_z)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


@mcp.tool()
def bandingkan_hubble_tension(
    z: Annotated[float, Field(description="Redshift kosmologis (harus > 0).")],
) -> dict:
    """
    Membandingkan luminosity distance (Mpc) dan distance modulus (mag) antara
    model alam semesta awal Planck 2018 (H0 = 67.66) dan alam semesta lokal SH0ES (H0 = 73.04)
    pada redshift z untuk mengkuantifikasi Hubble Tension.
    """
    nilai_z = _validasi_redshift(z, wajib_positif=True)

    dl_planck = Planck18.luminosity_distance(nilai_z).to(u.Mpc).value
    dl_shoes = SH0ES.luminosity_distance(nilai_z).to(u.Mpc).value

    mu_planck = Planck18.distmod(nilai_z).value
    mu_shoes = SH0ES.distmod(nilai_z).value

    selisih_mpc = dl_planck - dl_shoes
    selisih_persen = (selisih_mpc / dl_shoes) * 100.0

    hasil = {
        "redshift_z": nilai_z,
        "asumsi_parameter": {
            "Planck18": {"H0": float(Planck18.H0.value), "Om0": float(Planck18.Om0)},
            "SH0ES": {"H0": float(SH0ES.H0.value), "Om0": float(SH0ES.Om0)},
        },
        "Planck18_dL_Mpc": float(round(dl_planck, 4)),
        "SH0ES_dL_Mpc": float(round(dl_shoes, 4)),
        "selisih_dL_Mpc": float(round(selisih_mpc, 4)),
        "selisih_persen": float(round(selisih_persen, 4)),
        "Planck18_distance_modulus_mag": float(round(mu_planck, 4)),
        "SH0ES_distance_modulus_mag": float(round(mu_shoes, 4)),
    }

    peringatan = _cek_batas_rekombinasi(nilai_z)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
