import math
from typing import Annotated, Literal

import astropy.units as u
from astropy.cosmology import (
    CosmologyError,
    FlatLambdaCDM,
    Planck15,
    Planck18,
    WMAP9,
    z_at_value,
)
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

MODEL_KOSMOLOGI: dict[str, tuple[str, FlatLambdaCDM]] = {
    "Planck18": ("Planck18 (Flat Lambda-CDM)", Planck18),
    "Planck15": ("Planck15 (Flat Lambda-CDM)", Planck15),
    "WMAP9": ("WMAP9 (Flat Lambda-CDM)", WMAP9),
    "SH0ES": ("SH0ES (Riess et al. 2022, Flat Lambda-CDM)", SH0ES),
}

BATAS_REKOMBINASI_Z = 1100.0
BATAS_MAKSIMUM_Z = 1e6
BATAS_MAKSIMUM_Z_INVERSE = 1e4

JenisBesaranInverse = Literal[
    "luminosity_distance",
    "comoving_distance",
    "distance_modulus",
    "lookback_time",
]


def _pilih_model(model: str) -> tuple[str, FlatLambdaCDM]:
    """Memilih objek kosmologi Astropy dari daftar preset tervalidasi."""
    if model not in MODEL_KOSMOLOGI:
        opsi = ", ".join(MODEL_KOSMOLOGI.keys())
        raise ToolError(f"Model kosmologi '{model}' tidak dikenal. Pilih salah satu: {opsi}.")
    return MODEL_KOSMOLOGI[model]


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


def _validasi_angka_positif(nilai: float, nama_besaran: str) -> float:
    """Memastikan nilai input observasional riil, berhingga, dan positif."""
    try:
        angka = float(nilai)
    except (TypeError, ValueError) as exc:
        raise ToolError(f"Nilai {nama_besaran} harus berupa angka.") from exc

    if not math.isfinite(angka) or angka <= 0:
        raise ToolError(f"Nilai {nama_besaran} harus berupa bilangan positif berhingga.")

    return angka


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
    model: Annotated[
        str,
        Field(description="Preset model Flat Lambda-CDM: Planck18 (default), Planck15, WMAP9, atau SH0ES."),
    ] = "Planck18",
) -> dict:
    """
    Menghitung jarak kosmologis (Comoving, Luminosity, dan Angular Diameter Distance)
    dalam satuan Megaparsec (Mpc) menggunakan model standar Lambda-CDM.
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)
    label_model, cosmo = _pilih_model(model)

    d_c = cosmo.comoving_distance(nilai_z).to(u.Mpc).value
    d_l = cosmo.luminosity_distance(nilai_z).to(u.Mpc).value
    d_a = cosmo.angular_diameter_distance(nilai_z).to(u.Mpc).value

    hasil = {
        "redshift_z": nilai_z,
        "model": label_model,
        "parameter_model": {
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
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
    model: Annotated[
        str,
        Field(description="Preset model Flat Lambda-CDM: Planck18 (default), Planck15, WMAP9, atau SH0ES."),
    ] = "Planck18",
) -> dict:
    """
    Menghitung laju ekspansi H(z) dalam km/s/Mpc, usia alam semesta pada redshift z,
    dan lookback time dalam miliar tahun (Gyr).
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)
    label_model, cosmo = _pilih_model(model)

    hz = cosmo.H(nilai_z).to(u.km / u.s / u.Mpc).value
    age = cosmo.age(nilai_z).to(u.Gyr).value
    lookback = cosmo.lookback_time(nilai_z).to(u.Gyr).value

    hasil = {
        "redshift_z": nilai_z,
        "model": label_model,
        "parameter_model": {
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
        },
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


@mcp.tool()
def cari_redshift_dari_jarak(
    nilai: Annotated[
        float,
        Field(description="Nilai besaran observasional (Mpc untuk jarak, mag untuk modulus jarak, Gyr untuk lookback time)."),
    ],
    jenis_besaran: Annotated[
        JenisBesaranInverse,
        Field(description="Jenis besaran input: 'luminosity_distance', 'comoving_distance', 'distance_modulus', atau 'lookback_time'."),
    ] = "luminosity_distance",
    model: Annotated[
        str,
        Field(description="Preset model Flat Lambda-CDM: Planck18 (default), Planck15, WMAP9, atau SH0ES."),
    ] = "Planck18",
) -> dict:
    """
    Menyelesaikan inversi kosmologis untuk mencari redshift z dari besaran jarak,
    distance modulus (mag), atau lookback time (Gyr) menggunakan solver numerik Astropy.
    """
    angka = _validasi_angka_positif(nilai, jenis_besaran)
    label_model, cosmo = _pilih_model(model)

    konfigurasi_fungsi = {
        "luminosity_distance": (cosmo.luminosity_distance, u.Mpc, "Mpc"),
        "comoving_distance": (cosmo.comoving_distance, u.Mpc, "Mpc"),
        "distance_modulus": (cosmo.distmod, u.mag, "mag"),
        "lookback_time": (cosmo.lookback_time, u.Gyr, "Gyr"),
    }

    if jenis_besaran not in konfigurasi_fungsi:
        opsi = ", ".join(konfigurasi_fungsi.keys())
        raise ToolError(f"Jenis besaran '{jenis_besaran}' tidak dikenal. Pilih salah satu: {opsi}.")

    fungsi_cosmo, satuan, label_satuan = konfigurasi_fungsi[jenis_besaran]
    batas_atas = float(fungsi_cosmo(BATAS_MAKSIMUM_Z_INVERSE).to(satuan).value)

    if jenis_besaran == "lookback_time":
        usia_alam_semesta = float(cosmo.age(0).to(u.Gyr).value)
        if angka >= usia_alam_semesta:
            raise ToolError(
                f"Lookback time ({angka} Gyr) tidak boleh melebihi usia alam semesta model {model} ({usia_alam_semesta:.4f} Gyr)."
            )

    if angka > batas_atas:
        raise ToolError(
            f"Nilai {jenis_besaran}={angka} {label_satuan} melampaui batas solver z <= {BATAS_MAKSIMUM_Z_INVERSE:g} ({batas_atas:.4f} {label_satuan})."
        )

    z_bawah = 1e-8 if jenis_besaran == "distance_modulus" else 0.0

    try:
        z_solusi = float(
            z_at_value(
                fungsi_cosmo,
                angka * satuan,
                zmin=z_bawah,
                zmax=BATAS_MAKSIMUM_Z_INVERSE,
            )
        )
    except CosmologyError as exc:
        raise ToolError(f"Solver redshift gagal konvergen untuk {jenis_besaran}={angka} {label_satuan}.") from exc

    hasil = {
        "redshift_z": float(round(z_solusi, 6)),
        "jenis_besaran": jenis_besaran,
        "nilai_input": angka,
        "satuan": label_satuan,
        "model": label_model,
        "parameter_model": {
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
        },
    }

    peringatan = _cek_batas_rekombinasi(z_solusi)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


@mcp.tool()
def hitung_skala_dan_volume(
    z: Annotated[float, Field(description="Redshift kosmologis (harus >= 0).")],
    model: Annotated[
        str,
        Field(description="Preset model Flat Lambda-CDM: Planck18 (default), Planck15, WMAP9, atau SH0ES."),
    ] = "Planck18",
) -> dict:
    """
    Menghitung skala fisik sudut (kpc/arcsec dan kpc/arcmin) untuk konversi ukuran
    observasi galaksi/gugus serta volume comoving survei (Gpc^3) pada redshift z.
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)
    label_model, cosmo = _pilih_model(model)

    kpc_arcmin = cosmo.kpc_proper_per_arcmin(nilai_z).to(u.kpc / u.arcmin).value
    kpc_arcsec = cosmo.kpc_proper_per_arcmin(nilai_z).to(u.kpc / u.arcsec).value
    vc_gpc3 = cosmo.comoving_volume(nilai_z).to(u.Gpc**3).value
    dvc_gpc3_sr = cosmo.differential_comoving_volume(nilai_z).to(u.Gpc**3 / u.sr).value

    hasil = {
        "redshift_z": nilai_z,
        "model": label_model,
        "parameter_model": {
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
        },
        "skala_fisik_kpc_per_arcsec": float(round(kpc_arcsec, 4)),
        "skala_fisik_kpc_per_arcmin": float(round(kpc_arcmin, 4)),
        "comoving_volume_Gpc3": float(round(vc_gpc3, 4)),
        "differential_comoving_volume_Gpc3_per_sr": float(round(dvc_gpc3_sr, 4)),
    }

    peringatan = _cek_batas_rekombinasi(nilai_z)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


@mcp.tool()
def hitung_parameter_densitas(
    z: Annotated[float, Field(description="Redshift kosmologis (harus >= 0).")],
    model: Annotated[
        str,
        Field(description="Preset model Flat Lambda-CDM: Planck18 (default), Planck15, WMAP9, atau SH0ES."),
    ] = "Planck18",
) -> dict:
    """
    Menghitung kerapatan kritis alam semesta rho_c(z) serta evolusi parameter densitas
    materi Omega_m(z), energi gelap Omega_Lambda(z), foton Omega_gamma(z), dan neutrino Omega_nu(z).
    """
    nilai_z = _validasi_redshift(z, wajib_positif=False)
    label_model, cosmo = _pilih_model(model)

    rho_c_cgs = cosmo.critical_density(nilai_z).to(u.g / u.cm**3).value
    rho_c_msun = cosmo.critical_density(nilai_z).to(u.Msun / u.Mpc**3).value

    hasil = {
        "redshift_z": nilai_z,
        "model": label_model,
        "parameter_model": {
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
        },
        "critical_density_g_cm3": float(f"{rho_c_cgs:.6e}"),
        "critical_density_Msun_Mpc3": float(round(rho_c_msun, 2)),
        "Omega_m_z": float(round(float(cosmo.Om(nilai_z)), 6)),
        "Omega_de_z": float(round(float(cosmo.Ode(nilai_z)), 6)),
        "Omega_gamma_z": float(f"{float(cosmo.Ogamma(nilai_z)):.6e}"),
        "Omega_nu_z": float(f"{float(cosmo.Onu(nilai_z)):.6e}"),
    }

    peringatan = _cek_batas_rekombinasi(nilai_z)
    if peringatan:
        hasil["catatan_fisis"] = peringatan

    return hasil


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
