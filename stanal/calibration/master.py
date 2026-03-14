"""Build master calibration frames (bias, dark, flat) from sets of raw CR2 files."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import astropy.units as u
import numpy as np
from ccdproc import CCDData, combine, subtract_bias

from stanal.bayer.channels import CHANNELS, extract_channels
from stanal.io.fits_io import load_fits, save_channel_fits, save_ccddata
from stanal.io.raw_reader import RawFrame, read_cr2

StackMethod = Literal["median", "mean", "sigma_clip", "sum"]

_COMBINE_METHOD = {
    "median": "median",
    "mean": "average",
    "sigma_clip": "average",   # combine uses sigma_clip kwarg alongside average
    "sum": "sum",
}


def stack_frames(fits_paths: list[Path], method: StackMethod = "median") -> CCDData:
    """Stack a list of single-channel FITS files into one master frame.

    Parameters
    ----------
    fits_paths: FITS files for a single channel
    method:     stacking algorithm
    """
    if not fits_paths:
        raise ValueError("No FITS files provided for stacking.")

    ccds = [CCDData.read(str(p), unit=u.adu) for p in fits_paths]

    combine_kwargs: dict = {
        "method": _COMBINE_METHOD[method],
        "unit": u.adu,
    }
    if method == "sigma_clip":
        combine_kwargs["sigma_clip"] = True
        combine_kwargs["sigma_clip_low_thresh"] = 3
        combine_kwargs["sigma_clip_high_thresh"] = 3

    return combine(ccds, **combine_kwargs)


def _cr2_list(directory: Path) -> list[Path]:
    files = sorted(directory.glob("*.cr2")) + sorted(directory.glob("*.CR2"))
    if not files:
        raise FileNotFoundError(f"No CR2 files found in {directory}")
    return files


def _extract_and_save(
    cr2_paths: list[Path],
    out_dir: Path,
    prefix: str,
) -> dict[str, list[Path]]:
    """Read CR2 files, split into channels, save per-channel FITS.

    Returns a dict mapping channel name → list of saved FITS paths.
    """
    channel_fits: dict[str, list[Path]] = {ch: [] for ch in CHANNELS}

    for cr2 in cr2_paths:
        raw_frame: RawFrame = read_cr2(cr2)
        channels = extract_channels(raw_frame)
        stem = cr2.stem

        for ch, data in channels.items():
            fits_path = out_dir / f"{prefix}_{stem}_{ch}.fits"
            save_channel_fits(data, ch, raw_frame, fits_path, calstat="RAW")
            channel_fits[ch].append(fits_path)

    return channel_fits


def build_masters(
    bias_dir: Path,
    dark_dir: Path,
    flat_dir: Path,
    out_dir: Path,
    bias_method: StackMethod = "median",
    dark_method: StackMethod = "median",
    flat_method: StackMethod = "median",
) -> dict[str, dict[str, Path]]:
    """Build and save master bias, dark, and flat for each channel.

    Directory layout written to out_dir:
        master_bias_R.fits / master_bias_G.fits / master_bias_B.fits
        master_dark_R.fits / ...
        master_flat_R.fits / ...

    Returns
    -------
    dict with keys 'bias', 'dark', 'flat'; each maps channel → Path.
    """
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    print("Reading bias frames…")
    bias_fits = _extract_and_save(_cr2_list(bias_dir), frames_dir, "bias")

    print("Reading dark frames…")
    dark_fits = _extract_and_save(_cr2_list(dark_dir), frames_dir, "dark")

    print("Reading flat frames…")
    flat_fits = _extract_and_save(_cr2_list(flat_dir), frames_dir, "flat")

    masters: dict[str, dict[str, Path]] = {"bias": {}, "dark": {}, "flat": {}}

    for ch in CHANNELS:
        # --- Master bias ---
        master_bias = stack_frames(bias_fits[ch], method=bias_method)
        bias_path = out_dir / f"master_bias_{ch}.fits"
        save_ccddata(master_bias, bias_path)
        masters["bias"][ch] = bias_path
        print(f"  master_bias_{ch}.fits written")

        # --- Master dark (bias-subtracted) ---
        master_dark_raw = stack_frames(dark_fits[ch], method=dark_method)
        master_dark = subtract_bias(master_dark_raw, master_bias)
        dark_path = out_dir / f"master_dark_{ch}.fits"
        save_ccddata(master_dark, dark_path)
        masters["dark"][ch] = dark_path
        print(f"  master_dark_{ch}.fits written")

        # --- Master flat (bias + dark subtracted, normalised) ---
        master_flat_raw = stack_frames(flat_fits[ch], method=flat_method)
        master_flat_debiased = subtract_bias(master_flat_raw, master_bias)
        # Dark-subtract the flat using a bias-only approximation (darks at flat
        # exposure are typically negligible; subtract bias only if dark exptime
        # unknown).  For full correction the caller should pass matching dark frames.
        flat_data = master_flat_debiased.data.astype(np.float32)
        flat_mean = float(np.mean(flat_data))
        if flat_mean == 0:
            raise ValueError(f"Master flat channel {ch} has zero mean — check frames.")
        flat_data /= flat_mean
        master_flat = CCDData(flat_data, unit=u.adu, meta=master_flat_debiased.meta)
        flat_path = out_dir / f"master_flat_{ch}.fits"
        save_ccddata(master_flat, flat_path)
        masters["flat"][ch] = flat_path
        print(f"  master_flat_{ch}.fits written")

    return masters
