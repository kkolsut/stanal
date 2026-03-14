# stanal

DSLR Astronomical Photometry & Variable Star Analysis Pipeline.

Processes Canon CR2 RAW frames into calibrated per-channel FITS files, performs aperture photometry, builds lightcurves, finds periods, and classifies variable star types.

> **Current status:** Stage 1 (data reduction) is implemented. Stages 2 and 3 are in progress.

---

## Installation

Requires Python 3.11+.

```bash
git clone <repo-url>
cd stanal
pip install -e .
```

To install optional dependencies needed for later stages (photometry, plotting, database):

```bash
pip install -e ".[full]"
```

---

## Stage 1 — Data Reduction

Produces calibrated per-channel FITS files from raw CR2 frames. Output is fully compatible with DS9, AstroImageJ, and any FITS-aware tool.

### 1. Build master calibration frames

Provide directories of bias, dark, and flat CR2 frames:

```bash
stanal calibrate --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/
```

Custom stacking methods per frame type (default is `median` for all):

```bash
stanal calibrate \
    --bias ./bias/ --dark ./dark/ --flat ./flat/ --out ./masters/ \
    --bias-method mean \
    --dark-method sigma_clip \
    --flat-method median
```

Available stacking methods: `median`, `mean`, `sigma_clip`, `sum`.

Masters written to `./masters/`:
```
master_bias_R.fits   master_bias_G.fits   master_bias_B.fits
master_dark_R.fits   master_dark_G.fits   master_dark_B.fits
master_flat_R.fits   master_flat_G.fits   master_flat_B.fits
```

### 2. Reduce a science frame

```bash
stanal reduce ./light_001.cr2 --masters ./masters/ --out ./reduced/
```

Output per frame (6 files):
```
light_001_R_raw.fits   light_001_G_raw.fits   light_001_B_raw.fits
light_001_R_cal.fits   light_001_G_cal.fits   light_001_B_cal.fits
```

`*_raw.fits` — Bayer channel extracted, no calibration applied (`CALSTAT=RAW`)
`*_cal.fits` — bias + dark (exposure-scaled) + flat corrected (`CALSTAT=BDF`)

---

## FITS Header Keywords

Every file written by stanal includes:

| Keyword   | Description                          |
|-----------|--------------------------------------|
| `EXPTIME` | Exposure time in seconds             |
| `DATE-OBS` | Observation date/time (UTC, ISO-8601) |
| `CHANNEL` | Bayer channel: `R`, `G`, or `B`     |
| `CAMERA`  | Camera make and model                |
| `BAYERPAT` | Raw Bayer pattern (e.g. `RGGB`)     |
| `ISO`     | ISO speed                            |
| `GAIN`    | Effective gain (mirrors ISO)         |
| `CALSTAT` | Calibration status (`RAW` / `BDF`)  |

---

## Supported Cameras

| Camera type         | Support                          |
|---------------------|----------------------------------|
| Canon DSLR (CR2)    | Full — current target            |
| Other RAW formats   | Likely works via rawpy; untested |
| Mono astro camera   | Planned (Stage 2+)               |

---

## Project Structure

```
stanal/
├── pyproject.toml
├── README.md
├── PLAN.md                    # full pipeline design
├── docs/                      # detailed documentation (in progress)
└── stanal/
    ├── cli.py                 # CLI entry points
    ├── io/
    │   ├── raw_reader.py      # CR2 → raw Bayer array + EXIF metadata
    │   └── fits_io.py         # read/write per-channel FITS
    ├── bayer/
    │   └── channels.py        # RGGB split → R, G, B half-resolution arrays
    └── calibration/
        ├── master.py          # build master bias / dark / flat
        └── calibrate.py       # apply masters to science frame
```

---

## Roadmap

| Stage | Description                                      | Status      |
|-------|--------------------------------------------------|-------------|
| 1     | Data reduction — calibrated FITS output          | Done        |
| 2     | Photometry — source detection, aperture phot, DB | Planned     |
| 3     | Analysis — lightcurves, period finding, classification, live plots | Planned |
