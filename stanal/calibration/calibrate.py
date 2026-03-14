"""Apply master calibration frames to a science CR2 to produce calibrated FITS."""

from __future__ import annotations

from pathlib import Path

import astropy.units as u
from ccdproc import CCDData, flat_correct, subtract_bias, subtract_dark

from stanal.bayer.channels import CHANNELS, extract_channels
from stanal.io.fits_io import load_fits, save_channel_fits, save_ccddata
from stanal.io.raw_reader import RawFrame, read_cr2


def _load_master(masters_dir: Path, kind: str, channel: str) -> CCDData:
    path = masters_dir / f"master_{kind}_{channel}.fits"
    if not path.exists():
        raise FileNotFoundError(f"Master {kind} for channel {channel} not found: {path}")
    return CCDData.read(str(path), unit=u.adu)


def calibrate_frame(
    cr2_path: str | Path,
    masters_dir: str | Path,
    out_dir: str | Path,
) -> dict[str, dict[str, Path]]:
    """Reduce one CR2 science frame using pre-built master calibration files.

    Writes per-channel raw and calibrated FITS:
        <out_dir>/<stem>_<CH>_raw.fits   — after Bayer split (CALSTAT=RAW)
        <out_dir>/<stem>_<CH>_cal.fits   — after bias/dark/flat (CALSTAT=BDF)

    Returns
    -------
    dict with keys 'raw' and 'cal', each mapping channel → Path.
    """
    cr2_path = Path(cr2_path)
    masters_dir = Path(masters_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = cr2_path.stem
    raw_frame: RawFrame = read_cr2(cr2_path)
    channels = extract_channels(raw_frame)

    output: dict[str, dict[str, Path]] = {"raw": {}, "cal": {}}

    for ch, data in channels.items():
        # Save the raw (un-calibrated) channel FITS
        raw_path = out_dir / f"{stem}_{ch}_raw.fits"
        save_channel_fits(data, ch, raw_frame, raw_path, calstat="RAW")
        output["raw"][ch] = raw_path

        # Load the raw FITS back as CCDData so ccdproc can work with headers
        science = load_fits(raw_path)

        # Load masters
        master_bias = _load_master(masters_dir, "bias", ch)
        master_dark = _load_master(masters_dir, "dark", ch)
        master_flat = _load_master(masters_dir, "flat", ch)

        # Bias subtraction
        calibrated = subtract_bias(science, master_bias)

        # Dark subtraction — scale by exposure time ratio when exptimes differ
        calibrated = subtract_dark(
            calibrated,
            master_dark,
            exposure_time="EXPTIME",
            exposure_unit=u.second,
            scale=True,
        )

        # Flat-field correction
        calibrated = flat_correct(calibrated, master_flat)

        # Update calibration status in header
        calibrated.meta["CALSTAT"] = "BDF"

        cal_path = out_dir / f"{stem}_{ch}_cal.fits"
        save_ccddata(calibrated, cal_path)
        output["cal"][ch] = cal_path

        print(f"  {cal_path.name} written")

    return output
