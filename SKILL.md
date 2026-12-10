---
name: cosmological-calculator
description: Exact observational cosmology calculations using Astropy (Flat Lambda-CDM). Use whenever a user asks for cosmological distances (comoving, luminosity, angular diameter), cosmic age, lookback time, Hubble parameter H(z), inverse redshift solving from distance/magnitude/time, angular scale (kpc/arcsec), comoving survey volume, critical density, or Hubble tension comparisons between Planck 2018 and SH0ES.
---

# Cosmological Calculator Skill

This skill connects the AI agent to an exact numerical integration engine (`astropy.cosmology`) to eliminate LLM arithmetic hallucinations in astrophysics and observational cosmology.

## Supported Cosmological Models & MCP Resources
All forward and inverse tools (except `bandingkan_hubble_tension`, which compares `Planck18` against `SH0ES`) accept an optional `model` parameter:
- `Planck18` (default): $H_0 = 67.66\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.30966$
- `Planck15`: $H_0 = 67.74\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.3075$
- `WMAP9`: $H_0 = 69.32\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.2865$
- `SH0ES`: $H_0 = 73.04\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.315$

Read-only MCP resources exposed by the server:
- `cosmology://models`: JSON catalog of all supported presets (`H0`, `Om0`, `Ode0`, `Tcmb0`, `Neff`, `age(0)`, Hubble distance, and Hubble time).
- `cosmology://constants`: JSON reference of Astropy physical constants (`c`, `G`, `M_sun`, `Mpc`, `arcsec/rad`) and domain validation bounds.

Reusable MCP prompt templates:
- `analisis_objek_kosmologis(z, model="Planck18")`: Multi-tool observational audit workflow for a source at redshift $z$.
- `investigasi_hubble_tension(z)`: Structured comparison workflow between Planck 2018 and SH0ES at redshift $z$.

## When to Use This Skill
Trigger the MCP tools whenever the user mentions:
- Redshift ($z$) distance conversions (Megaparsecs or light-years)
- Luminosity distance ($d_L$), comoving distance ($d_C$), or angular diameter distance ($d_A$)
- Distance modulus ($\mu = m - M$) for Type Ia supernovae or standard candles
- Age of the universe at redshift $z$, photon lookback time ($\text{Gyr}$), or expansion rate $H(z)$
- Solving redshift $z$ from a known distance, distance modulus, or lookback time
- Converting galaxy/cluster angular size ($\text{arcsec}$ / $\text{arcmin}$) to physical size ($\text{kpc}$) or computing survey comoving volume ($\text{Gpc}^3$)
- Critical density $\rho_c(z)$ and density parameters $\Omega_m(z), \Omega_\Lambda(z), \Omega_\gamma(z), \Omega_\nu(z)$
- Quantifying the **Hubble Tension** between early-universe CMB (**Planck 2018**) and local distance-ladder (**SH0ES**) measurements

## Tool Selection & Execution Rules

1. **`hitung_jarak_kosmologi(z, model="Planck18")`**
   - **Input:** `z` (float, must be $\ge 0$), optional `model`.
   - **Output:** $d_C$, $d_L$, and $d_A$ in $\text{Mpc}$.
   - **Rule:** Never estimate Friedmann integrals manually; always call this tool first.

2. **`hitung_waktu_kosmologi(z, model="Planck18")`**
   - **Input:** `z` (float, must be $\ge 0$), optional `model`.
   - **Output:** $H(z)$ in $\text{km s}^{-1}\text{ Mpc}^{-1}$, cosmic age at $z$ in $\text{Gyr}$, and lookback time in $\text{Gyr}$.

3. **`bandingkan_hubble_tension(z)`**
   - **Input:** `z` (float, must be $> 0$).
   - **Output:** Side-by-side comparison of $d_L$ ($\text{Mpc}$) and distance modulus $\mu$ ($\text{mag}$) between Planck 2018 ($H_0 = 67.66, \Omega_{m,0} = 0.30966$) and SH0ES ($H_0 = 73.04, \Omega_{m,0} = 0.315$), including absolute and percentage differences.

4. **`cari_redshift_dari_jarak(nilai, jenis_besaran="luminosity_distance", model="Planck18")`**
   - **Input:** `nilai` (float $> 0$), `jenis_besaran` in `{"luminosity_distance", "comoving_distance", "distance_modulus", "lookback_time"}`, optional `model`.
   - **Output:** Numerically inverted redshift $z$ via `astropy.cosmology.z_at_value`.

5. **`hitung_skala_dan_volume(z, model="Planck18")`**
   - **Input:** `z` (float, must be $\ge 0$), optional `model`.
   - **Output:** Physical transverse scale in $\text{kpc/arcsec}$ and $\text{kpc/arcmin}$, all-sky comoving volume $V_c(z)$ in $\text{Gpc}^3$, and differential comoving volume $dV_c/dz/d\Omega$ in $\text{Gpc}^3\text{ sr}^{-1}$.

6. **`hitung_parameter_densitas(z, model="Planck18")`**
   - **Input:** `z` (float, must be $\ge 0$), optional `model`.
   - **Output:** Critical density $\rho_c(z)$ ($\text{g cm}^{-3}$ and $M_\odot\text{ Mpc}^{-3}$) and epoch density parameters $\Omega_m(z)$, $\Omega_\Lambda(z)$, $\Omega_\gamma(z)$, $\Omega_\nu(z)$.

## Edge Cases & Physical Interpretation
- If $z < 0$: Do not call the tools for cosmological expansion; explain that negative redshift (blueshift) is dominated by local peculiar velocity rather than Hubble flow.
- If $z > 1100$: Mention the recombination epoch warning returned by the tool, noting that optical observations cannot penetrate the ionized plasma prior to CMB decoupling.
- When reporting results, explicitly cite the cosmological model parameters (`H0` and `Om0`) returned in the JSON payload or `cosmology://models`.
