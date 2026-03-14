# stanal — DSLR Astronomical Photometry & Variable Star Analysis Pipeline

## Context
Building a Python pipeline for real-time astronomical data reduction and variable star photometry from Canon DSLR images (CR2 format). Images are acquired in multiple exposures over a session; the tool must process each frame as it arrives, accumulate per-star lightcurves across all channels (R, G, B extracted from Bayer matrix), find periods, and classify variable star types automatically. CLI-first with matplotlib live plots; architecture must allow a web UI (Streamlit/Dash) to be layered on top later.

---

## Build Stages

### Stage 1 — MVP: Data Reduction (start here)

Produces calibrated per-channel FITS files from raw CR2 frames.
Fully useful on its own — output can be inspected in DS9, AstroImageJ, etc.

**Files to build:**
| File | Purpose |
|---|---|
| `pyproject.toml` | packaging + deps (`rawpy`, `numpy`, `astropy`, `ccdproc`) |
| `stanal/io/raw_reader.py` | read CR2 → raw Bayer array |
| `stanal/bayer/channels.py` | RGGB split → R, G, B arrays |
| `stanal/io/fits_io.py` | save/load per-channel FITS with header |
| `stanal/calibration/master.py` | stack bias/dark/flat frames (configurable method) |
| `stanal/calibration/calibrate.py` | apply masters → calibrated FITS |
| `stanal/cli.py` | `stanal calibrate` + `stanal reduce` commands only |

**CLI at Stage 1:**
```bash
stanal calibrate --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/
stanal reduce ./light_001.cr2 --masters ./masters/ --out ./reduced/
```

**Output:** `frame_001_R_raw.fits`, `frame_001_R_cal.fits` (and G, B equivalents)

---

### Stage 2 — Photometry

Adds source detection, aperture photometry, plate solving, and database storage.
Requires Stage 1 calibrated FITS as input.

**Files to build:** `sources.py`, `aperture.py`, `solver.py`, `crossmatch.py`, `store.py`
**Adds CLI:** `stanal watch`, `stanal reduce` (extended with photometry)

---

### Stage 3 — Analysis & Real-time

Adds lightcurve building, period finding, variable classification, live plots, export.

**Files to build:** `builder.py`, `period.py`, `classifier.py`, `export.py`, `live_plot.py`, `watcher.py`, `api.py`
**Adds CLI:** `stanal classify`, `stanal export`, `stanal show-lc`

---

## Technology Stack

| Concern | Library |
|---|---|
| RAW reading (CR2) | `rawpy` (wraps LibRaw) |
| Bayer channel split | Custom NumPy slicing (no demosaicing) |
| Image calibration | `ccdproc` + `astropy.nddata` |
| Source detection | `sep` (fast Source Extractor wrapper) |
| Aperture photometry | `sep` |
| Plate solving | `astroquery.astrometry_net` (online) |
| Star cross-matching | `astropy.coordinates.SkyCoord.match_to_catalog_sky` |
| Lightcurve storage | PostgreSQL (primary) via SQLAlchemy; SQLite supported as offline fallback |
| Period finding | `astropy.timeseries.LombScargle` |
| Variable classification | Rule-based on period + Fourier coefficients |
| File watching | `watchdog` |
| Live plots | `matplotlib` (interactive mode) |
| CLI | `typer` |

---

## Project Structure

```
stanal/
├── pyproject.toml
├── PLAN.md
├── stanal/
│   ├── __init__.py
│   ├── cli.py                  # typer CLI entry points
│   ├── io/
│   │   ├── raw_reader.py       # rawpy CR2 → numpy array (raw Bayer)
│   │   └── fits_io.py          # write per-channel FITS with full header; load FITS
│   ├── calibration/
│   │   ├── master.py           # build master bias/dark/flat from frame lists
│   │   └── calibrate.py        # apply masters to science frame
│   ├── bayer/
│   │   └── channels.py         # split RGGB Bayer → R, G (G1+G2 avg), B arrays
│   ├── detection/
│   │   └── sources.py          # SEP background subtraction + source extraction
│   ├── photometry/
│   │   └── aperture.py         # SEP aperture photometry per channel, error calc
│   ├── astrometry/
│   │   └── solver.py           # astrometry.net plate solve → astropy WCS
│   ├── matching/
│   │   └── crossmatch.py       # match detected sources across frames via WCS or pixel
│   ├── database/
│   │   ├── store.py            # SQLAlchemy models + CRUD (PostgreSQL / SQLite)
│   │   └── export.py           # export lightcurves to CSV / TXT / FITS table
│   ├── lightcurve/
│   │   ├── builder.py          # assemble timeseries per star/channel from DB
│   │   └── period.py           # Lomb-Scargle + Fourier decomposition (R21, φ21)
│   ├── classification/
│   │   └── classifier.py       # rule-based variable type from period + LC shape
│   ├── pipeline/
│   │   ├── frame.py            # process single frame end-to-end
│   │   └── watcher.py          # watchdog FileCreatedHandler → frame.py
│   └── display/
│       ├── live_plot.py        # matplotlib real-time lightcurve update
│       └── api.py              # thin data-access layer (foundation for future web UI)
```

---

## Pipeline Stages (per new frame)

```
New CR2 file detected
        │
        ▼
1. raw_reader.py       Read raw Bayer data as single 2D uint16 array (no demosaic)
        │
        ▼
2. channels.py         Extract R, G, B planes from RGGB Bayer pattern
        │
        ▼
3. fits_io.py          Save each channel as raw archival FITS with header:
                         EXPTIME, DATE-OBS, CHANNEL (R/G/B),
                         CAMERA, BAYERPAT, GAIN, ISO, CALSTAT=RAW
                       → frame_001_R_raw.fits, frame_001_G_raw.fits, frame_001_B_raw.fits
        │
        ▼
4. calibrate.py        Per-channel CCDData reduction (operates on FITS):
                         subtract master_bias_<channel>
                         subtract master_dark_<channel> (scaled by exptime ratio)
                         divide by master_flat_<channel> (normalized)
                       CALSTAT=BDF written to header
                       → frame_001_R_cal.fits, frame_001_G_cal.fits, frame_001_B_cal.fits
        │
        ▼
5. sources.py          Per-channel calibrated FITS: SEP background + source extraction
        │
        ▼
6. aperture.py         Per-channel: circular aperture photometry + sky annulus
        │
        ▼
7. solver.py           Plate solve G channel FITS → WCS written back to FITS header
        │
        ▼
8. crossmatch.py       Match sources to master star catalog (built from frame 1)
                       Fallback: pixel-distance matching if WCS unavailable
        │
        ▼
9. store.py            Insert measurements (flux R/G/B, time, errors) into DB
        │
        ▼
10. builder.py         Pull updated lightcurve per star
        │
        ▼
11. period.py          LombScargle if ≥ 20 points; Fourier decompose best period
        │
        ▼
12. classifier.py      Assign variable type (see rules below)
        │
        ▼
13. live_plot.py       Refresh matplotlib figure (phase-folded LC + periodogram)
```

---

## Camera Adaptability

The pipeline splits cleanly at the FITS boundary. Everything from step 4 (calibration)
onward is fully camera-agnostic — only the input stage changes when switching cameras.

| Camera type | Changes needed |
|---|---|
| Canon DSLR (current) | `raw_reader.py` + `channels.py` (steps 1–3) |
| Color astro camera (OSC) | Replace `raw_reader.py` only — camera outputs FITS directly, Bayer split logic stays the same |
| Mono astro camera + filter wheel | Remove `channels.py` entirely — camera outputs single-channel FITS per filter; R/G/B frames are separate exposures |

**Mono camera specifics** (e.g. ZWO ASI, QHY mono):
- Camera software (NINA, APT, SGP) saves each exposure directly as FITS — `raw_reader.py` becomes a trivial FITS passthrough
- No Bayer decomposition — `channels.py` is skipped
- Filter wheel provides R, G, B (and L, Hα, OIII…) as separate frame sequences
- Darks are matched by **temperature** (from FITS header `CCD-TEMP`) rather than just exposure time
- `GAIN` replaces ISO; `EGAIN` (e/ADU) enables proper photon noise calculation

The modular structure means a new camera adapter is just a new `io/` reader that outputs per-channel FITS — the rest of the pipeline is untouched.

---

## Bayer Channel Extraction (channels.py)

Canon CR2 uses RGGB Bayer pattern. Raw 2D array sliced at stride 2:

```python
R  = raw[0::2, 0::2]   # top-left of each 2x2 cell
G1 = raw[0::2, 1::2]   # top-right
G2 = raw[1::2, 0::2]   # bottom-left
B  = raw[1::2, 1::2]   # bottom-right
G  = (G1.astype(float) + G2.astype(float)) / 2  # combine greens
```

Output: three half-resolution arrays R, G, B — each treated as an independent channel for photometry.

---

## Calibration (master.py + calibrate.py)

### Master frame stacking — configurable per frame type

Calibration frames (bias, dark, flat) are also split into R/G/B channels and saved as
FITS before stacking, so each channel gets its own master. This correctly captures
per-channel filter response differences (especially in flat fields).

Supported stacking methods (set via CLI or config per frame type):

| Method | Description | Best for |
|---|---|---|
| `median` | Pixel-wise median **(default)** | Robust vs. hot pixels, cosmic rays |
| `mean` | Simple pixel-wise mean | Low frame counts (< 5) |
| `sigma_clip` | Sigma-clipped mean (astropy) | Large sets with outliers |
| `sum` | Raw sum | Rarely needed |

```bash
stanal calibrate --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/
# with custom stacking methods per frame type:
stanal calibrate ... --bias-method mean --dark-method sigma_clip --flat-method median
```

### Reduction formula (per channel, using ccdproc CCDData)

```
master_bias_ch  = stack(bias_ch_frames,  method=bias_method)
master_dark_ch  = stack(dark_ch_frames,  method=dark_method) - master_bias_ch
master_flat_ch  = stack(flat_ch_frames,  method=flat_method) - master_bias_ch - master_dark_ch_scaled
master_flat_ch /= master_flat_ch.mean()

calibrated_ch = (science_raw_ch - master_bias_ch - master_dark_ch_scaled) / master_flat_ch
```

---

## Database (store.py + export.py)

### Backend

**Primary: PostgreSQL** — recommended for all persistent sessions. Supports TimescaleDB
extension for native time-series partitioning on the `measurements` table.

**Fallback: SQLite** — for field/offline use with no server. Zero configuration.

Both are accessed through **SQLAlchemy** (ORM + Core). Switching backend = changing the
connection URL only. No code changes elsewhere.

```bash
# PostgreSQL
stanal watch ./lights/ --db postgresql://user:pass@localhost/stanal

# SQLite (offline / portable)
stanal watch ./lights/ --db sqlite:///session.db
```

### Schema

```sql
stars        (id SERIAL, ra DOUBLE, dec DOUBLE, x_ref FLOAT, y_ref FLOAT,
              name TEXT, group_name TEXT)

frames       (id SERIAL, filename TEXT, obs_time TIMESTAMPTZ,
              exptime FLOAT, camera TEXT, iso INT, gain FLOAT)

measurements (id SERIAL, star_id INT→stars, frame_id INT→frames,
              flux_r FLOAT, flux_g FLOAT, flux_b FLOAT,
              err_r  FLOAT, err_g  FLOAT, err_b  FLOAT,
              mag_r  FLOAT, mag_g  FLOAT, mag_b  FLOAT,
              fwhm   FLOAT, flag   INT)
              -- TimescaleDB: hypertable on obs_time via frame join

periods      (id SERIAL, star_id INT→stars, period FLOAT, power FLOAT,
              fap FLOAT, var_type TEXT, updated_at TIMESTAMPTZ)
```

### Export (export.py)

Exports lightcurve data per star or per group (`group_name` field on `stars` table).
Three output formats:

| Format | Extension | Use case |
|---|---|---|
| CSV | `.csv` | Excel, Pandas, general analysis |
| 3-column TXT | `.txt` | VARTOOLS, Period04, most variable star tools |
| FITS table | `.fits` | Archival, VizieR, AAVSO submission |

**3-column TXT format** (JD / magnitude / error — one channel per file):
```
# star_id=42  name=V1234_Cyg  channel=G  period=0.3842d  type=RRab
2460500.12345  12.345  0.012
2460500.19823  12.891  0.015
```

**CLI export commands:**
```bash
# single star, all channels
stanal export --star 42 --db postgresql://... --format csv --out ./export/

# all stars in a group, TXT format for VARTOOLS
stanal export --group field_A --db postgresql://... --format txt --out ./export/

# FITS table, one file per star
stanal export --star 42 --db postgresql://... --format fits --out ./export/

# export everything
stanal export --all --db postgresql://... --format csv --out ./export/
```

---

## Variable Star Classification Rules (classifier.py)

Uses: best period P, peak Lomb-Scargle power (FAP), Fourier amplitude ratio R21=A2/A1, peak-to-trough amplitude A_total, and light curve skewness.

| Type | Period | Amplitude | Shape cues |
|---|---|---|---|
| RRab (RR Lyrae) | 0.3–1.0 d | 0.5–1.5 mag | Steep rise, R21 ≈ 0.4–0.5 |
| RRc | 0.2–0.5 d | 0.2–0.6 mag | Nearly sinusoidal, R21 < 0.2 |
| W UMa (EW) | 0.22–0.8 d | 0.1–0.8 mag | Double minima, equal depth |
| Algol (EA) | 0.5–10 d | variable | Flat outside eclipse |
| Beta Lyr (EB) | 0.5–50 d | variable | Continuously variable |
| Classical Cepheid | 1–50 d | 0.2–2 mag | R21 ≈ 0.3–0.5, asymmetric |
| Mira/LPV | > 80 d | > 2.5 mag | Large amplitude, slow |
| Irregular/Unknown | — | — | Low LS power (FAP > 0.01) |

Classification priority: FAP threshold first (reject non-periodic), then period ranges, then shape metrics.

---

## CLI Commands (cli.py)

```bash
# Build master calibration frames (default: median stacking)
stanal calibrate --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/

# With custom stacking methods per frame type
stanal calibrate --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/ \
    --bias-method mean --dark-method sigma_clip --flat-method median

# Process a single frame manually
stanal reduce ./light_001.cr2 --masters ./masters/ --db ./session.db

# Start real-time watcher on incoming frames directory
stanal watch ./lights/ --masters ./masters/ --db ./session.db --plot

# Show lightcurve for a specific star
stanal show-lc --star 42 --db ./session.db --channel G

# Run period search and classification on all stars
stanal classify --db ./session.db --min-points 20
```

---

## Dependencies (pyproject.toml)

```
rawpy, numpy, astropy, ccdproc, sep, astroquery,
watchdog, typer, matplotlib, scipy,
sqlalchemy, psycopg2-binary
```

---

## Verification

1. **Unit test calibration**: create synthetic bias/dark/flat arrays → verify calibrated output
2. **Channel test**: load a real CR2, extract channels, verify R+G+B shapes are (H/2, W/2)
3. **Source detection**: run SEP on a synthetic star field, verify detection completeness
4. **End-to-end dry run**: feed 3 CR2 test frames through full pipeline, check DB populated
5. **Period recovery**: generate synthetic sinusoidal lightcurve with known period, verify LS recovers it within 1%
6. **Watcher test**: drop a file into watched directory, verify it processes within a few seconds
7. **Classification test**: synthetic RRab/EW/Cepheid lightcurves → verify correct type assigned
