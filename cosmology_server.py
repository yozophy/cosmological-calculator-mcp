import json
import math
from typing import Annotated, Literal

import astropy.constants as const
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

SUMBER_KALIBRASI_MODEL: dict[str, str] = {
    "Planck18": "Planck Collaboration 2018 (CMB early-universe baseline, default)",
    "Planck15": "Planck Collaboration 2015 (CMB legacy baseline)",
    "WMAP9": "Hinshaw et al. 2013 (WMAP 9-year CMB baseline)",
    "SH0ES": "Riess et al. 2022 (Local Cepheid-SN Ia distance ladder calibration)",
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


@mcp.resource(
    "cosmology://models",
    name="daftar_model_kosmologi",
    description="Katalog parameter model Flat Lambda-CDM yang didukung (Planck18, Planck15, WMAP9, SH0ES).",
    mime_type="application/json",
)
def daftar_model_kosmologi() -> str:
    """Mengembalikan definisi parameter eksak setiap preset model kosmologi."""
    katalog: dict[str, dict] = {}
    for kode, (label, cosmo) in MODEL_KOSMOLOGI.items():
        katalog[kode] = {
            "label": label,
            "sumber_kalibrasi": SUMBER_KALIBRASI_MODEL[kode],
            "H0_km_s_Mpc": float(cosmo.H0.value),
            "Om0": float(cosmo.Om0),
            "Ode0": float(cosmo.Ode0),
            "Tcmb0_K": float(cosmo.Tcmb0.to(u.K).value),
            "Neff": float(cosmo.Neff),
            "usia_alam_semesta_z0_Gyr": float(round(cosmo.age(0).to(u.Gyr).value, 4)),
            "jarak_hubble_Mpc": float(round(cosmo.hubble_distance.to(u.Mpc).value, 4)),
            "waktu_hubble_Gyr": float(round(cosmo.hubble_time.to(u.Gyr).value, 4)),
        }
    return json.dumps({"default_model": "Planck18", "models": katalog}, indent=2)


@mcp.resource(
    "cosmology://constants",
    name="konstanta_fisika_kosmologi",
    description="Konstanta fisika/astronomi Astropy dan batas domain numerik server kosmologi.",
    mime_type="application/json",
)
def konstanta_fisika_kosmologi() -> str:
    """Mengembalikan konstanta referensi Astropy dan batas validasi domain redshift."""
    payload = {
        "konstanta_astropy": {
            "kecepatan_cahaya_km_s": float(const.c.to(u.km / u.s).value),
            "konstanta_gravitasi_m3_kg_s2": float(const.G.value),
            "massa_matahari_kg": float(const.M_sun.value),
            "satu_megaparsec_m": float((1 * u.Mpc).to(u.m).value),
            "arcsec_per_radian": float((1 * u.rad).to(u.arcsec).value),
        },
        "batas_domain_server": {
            "batas_rekombinasi_z": BATAS_REKOMBINASI_Z,
            "batas_maksimum_z": BATAS_MAKSIMUM_Z,
            "batas_maksimum_z_inverse": BATAS_MAKSIMUM_Z_INVERSE,
        },
    }
    return json.dumps(payload, indent=2)


@mcp.prompt(
    name="analisis_objek_kosmologis",
    description="Template prompt terstruktur untuk mengaudit jarak, waktu kosmik, skala sudut, dan densitas pada redshift z.",
)
def analisis_objek_kosmologis(z: float, model: str = "Planck18") -> str:
    """Menyusun instruksi analisis observasional lengkap pada redshift z tertentu."""
    nilai_z = _validasi_redshift(z, wajib_positif=False)
    _pilih_model(model)
    return (
        f"Lakukan analisis kosmologi observasional lengkap untuk objek pada redshift z = {nilai_z} "
        f"menggunakan model '{model}'.\n"
        f"1. Panggil tool `hitung_jarak_kosmologi(z={nilai_z}, model='{model}')` untuk jarak comoving, luminositas, dan diameter sudut.\n"
        f"2. Panggil tool `hitung_waktu_kosmologi(z={nilai_z}, model='{model}')` untuk H(z), usia alam semesta saat emisi, dan lookback time.\n"
        f"3. Panggil tool `hitung_skala_dan_volume(z={nilai_z}, model='{model}')` untuk skala fisik (kpc/arcsec) dan volume comoving.\n"
        f"4. Panggil tool `hitung_parameter_densitas(z={nilai_z}, model='{model}')` untuk kerapatan kritis dan parameter Omega(z).\n"
        "5. Laporkan seluruh hasil beserta satuan eksak, sebutkan parameter model (H0 dan Om0), dan cantumkan catatan fisis jika z > 1100."
    )


@mcp.prompt(
    name="investigasi_hubble_tension",
    description="Template prompt untuk membandingkan prediksi jarak dan modulus jarak Planck 2018 vs SH0ES pada redshift z.",
)
def investigasi_hubble_tension(z: float) -> str:
    """Menyusun instruksi kuantifikasi diskrepansi Hubble Tension antara Planck 2018 dan SH0ES."""
    nilai_z = _validasi_redshift(z, wajib_positif=True)
    return (
        f"Kuantifikasi diskrepansi Hubble Tension pada redshift z = {nilai_z}.\n"
        f"1. Panggil tool `bandingkan_hubble_tension(z={nilai_z})` untuk memperoleh perbandingan luminosity distance (Mpc) "
        "dan distance modulus (mag) antara Planck 2018 dan SH0ES.\n"
        "2. Baca resource `cosmology://models` jika diperlukan detail kalibrasi H0 dan Om0 kedua model.\n"
        "3. Sajikan selisih absolut (Mpc dan mag) serta persentase perbedaan, lalu jelaskan implikasinya terhadap kalibrasi standard candle."
    )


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
