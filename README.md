# Cosmological Calculator MCP Server

A local Python **Model Context Protocol (MCP)** server connecting Large Language Models (LLMs) to `astropy.cosmology` (`Planck18`, `Planck15`, `WMAP9`, and `SH0ES` flat $\Lambda\text{CDM}$ models). It computes cosmological distances, cosmic age, lookback time, inverse redshifts, angular scales, survey volumes, density evolution, and Hubble tension comparisons over `stdio` transport without manual Friedmann integral approximations.

## Available Tools

1. **`hitung_jarak_kosmologi(z, model="Planck18")`**
   Computes comoving distance ($d_C$), luminosity distance ($d_L$), and angular diameter distance ($d_A$) in Megaparsecs ($\text{Mpc}$) under a flat $\Lambda\text{CDM}$ cosmology (`Planck18` default: $H_0 = 67.66\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.30966$). Requires $z \ge 0$.
2. **`hitung_waktu_kosmologi(z, model="Planck18")`**
   Computes the Hubble parameter $H(z)$ ($\text{km s}^{-1}\text{ Mpc}^{-1}$), age of the universe at redshift $z$, and lookback time in Gigayears ($\text{Gyr}$). Requires $z \ge 0$.
3. **`bandingkan_hubble_tension(z)`**
   Compares luminosity distance ($d_L$) and distance modulus ($\mu$) between **Planck 2018** ($H_0 = 67.66\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.30966$) and **SH0ES** ($H_0 = 73.04\text{ km s}^{-1}\text{ Mpc}^{-1}$, $\Omega_{m,0} = 0.315$). Requires $z > 0$.
4. **`cari_redshift_dari_jarak(nilai, jenis_besaran="luminosity_distance", model="Planck18")`**
   Numerically solves for redshift $z$ from `luminosity_distance` ($\text{Mpc}$), `comoving_distance` ($\text{Mpc}$), `distance_modulus` ($\text{mag}$), or `lookback_time` ($\text{Gyr}$) using `astropy.cosmology.z_at_value`.
5. **`hitung_skala_dan_volume(z, model="Planck18")`**
   Computes physical transverse scale ($\text{kpc arcsec}^{-1}$ and $\text{kpc arcmin}^{-1}$), all-sky comoving volume $V_c(z)$ ($\text{Gpc}^3$), and differential comoving volume $dV_c / dz / d\Omega$ ($\text{Gpc}^3\text{ sr}^{-1}$). Requires $z \ge 0$.
6. **`hitung_parameter_densitas(z, model="Planck18")`**
   Computes critical density $\rho_c(z)$ ($\text{g cm}^{-3}$ and $M_\odot\text{ Mpc}^{-3}$) and epoch density parameters $\Omega_m(z)$, $\Omega_\Lambda(z)$, $\Omega_\gamma(z)$, and $\Omega_\nu(z)$. Requires $z \ge 0$.

## Available MCP Resources & Prompts

* **Resources:**
  * `cosmology://models`: JSON catalog of supported $\Lambda\text{CDM}$ presets (`Planck18`, `Planck15`, `WMAP9`, `SH0ES`) with exact `H0`, `Om0`, `Ode0`, `Tcmb0`, `Neff`, `age(0)`, Hubble distance, and Hubble time.
  * `cosmology://constants`: JSON reference of Astropy physical constants (`c`, `G`, `M_sun`, `Mpc`, `arcsec/rad`) and domain validation bounds.
* **Prompts:**
  * `analisis_objek_kosmologis(z, model="Planck18")`: Multi-tool observational cosmology workflow for a source at redshift $z$.
  * `investigasi_hubble_tension(z)`: Structured comparison workflow quantifying Planck 2018 vs. SH0ES discrepancies at redshift $z$.

---

## Cosmological Physics Background

For a spatially flat $\Lambda\text{CDM}$ universe ($k = 0$), the expansion rate at redshift $z$ follows the Friedmann equation:

$$H(z) = H_0 \, E(z) = H_0 \sqrt{\Omega_{r,0}(1+z)^4 + \Omega_{m,0}(1+z)^3 + \Omega_{\Lambda,0}}$$

where:
* $H_0$: Present-day Hubble constant ($\text{km s}^{-1}\text{ Mpc}^{-1}$)
* $\Omega_{r,0}, \Omega_{m,0}, \Omega_{\Lambda,0}$: Present-day radiation, matter, and dark energy density parameters

### 1. Cosmological Distance Measures
* **Comoving Distance ($d_C$):** Spatial distance factoring out cosmic expansion:
  $$d_C(z) = \frac{c}{H_0} \int_0^z \frac{dz'}{E(z')}$$
* **Luminosity Distance ($d_L$):** Relates observed flux $F$ to intrinsic luminosity $L$ ($F = \frac{L}{4\pi d_L^2}$):
  $$d_L(z) = (1 + z) \, d_C(z)$$
* **Angular Diameter Distance ($d_A$):** Relates physical transverse size $D$ to observed angular size $\theta$ ($D = \theta \, d_A$):
  $$d_A(z) = \frac{d_C(z)}{1 + z}$$
* **Distance Modulus ($\mu$):** Difference between apparent magnitude ($m$) and absolute magnitude ($M$):
  $$\mu = m - M = 5 \log_{10}\left(\frac{d_L}{10\text{ pc}}\right) = 5 \log_{10}(d_L[\text{Mpc}]) + 25$$

### 2. Cosmic Age & Lookback Time
* **Lookback Time ($t_L$):** Photon travel time from redshift $z$ to an observer at $z = 0$:
  $$t_L(z) = \frac{1}{H_0} \int_0^z \frac{dz'}{(1+z')\,E(z')}$$
* **Age of the Universe at Redshift $z$ ($t(z)$):**
  $$t(z) = \frac{1}{H_0} \int_z^\infty \frac{dz'}{(1+z')\,E(z')}$$

---

## Installation & Verification

Requires Python 3.11 or newer.

```bash
git clone https://github.com/yozophy/cosmological-calculator-mcp.git
cd cosmological-calculator-mcp
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Run the automated test suite and the standalone `stdio` client check:

```bash
pytest -v
python test_client.py
```

---

## MCP Client Configuration

Register the server in your MCP client configuration (such as `claude_desktop_config.json`) using the virtual environment's Python executable:

```json
{
  "mcpServers": {
    "cosmological-calculator": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["/absolute/path/to/cosmological-calculator-mcp/cosmology_server.py"]
    }
  }
}
```

---

## Project Structure

```text
cosmological-calculator-mcp/
├── .github/
│   └── workflows/
│       └── ci.yml            # GitHub Actions pytest workflow
├── tests/
│   └── test_cosmology.py     # Unit and stdio integration tests
├── cosmology_server.py       # MCP Server implementation (MCPServer v2)
├── test_client.py            # Local stdio smoke-test client
├── SKILL.md                  # Agent skill instructions and edge-case rules
├── pyproject.toml            # Packaging metadata and pytest configuration
└── requirements.txt          # Direct runtime dependencies
```
