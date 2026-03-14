"""Save and load per-channel FITS files with a standardised header."""

from __future__ import annotations

from pathlib import Path

import astropy.units as u
import numpy as np
from astropy.io import fits
from ccdproc import CCDData

from stanal.io.raw_reader import RawFrame


def save_channel_fits(
    data: np.ndarray,
    channel: str,
    raw_frame: RawFrame,
    output_path: str | Path,
    calstat: str = "RAW",
) -> Path:
    """Write a single-channel array to a FITS file with a populated header.

    Parameters
    ----------
    data:        2-D array (float32 or uint16)
    channel:     'R', 'G', or 'B'
    raw_frame:   source metadata (EXPTIME, DATE-OBS, camera, ISO, Bayer)
    output_path: destination .fits file path (created / overwritten)
    calstat:     calibration status keyword ('RAW', 'B', 'BD', 'BDF')
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    hdu = fits.PrimaryHDU(data.astype(np.float32))
    hdr = hdu.header
    hdr["EXPTIME"] = (raw_frame.exptime, "[s] Exposure time")
    hdr["DATE-OBS"] = (raw_frame.date_obs, "Observation date (UTC)")
    hdr["CHANNEL"] = (channel, "Bayer channel (R/G/B)")
    hdr["CAMERA"] = (raw_frame.camera, "Camera model")
    hdr["BAYERPAT"] = (raw_frame.bayer_pattern, "Raw Bayer pattern")
    hdr["ISO"] = (raw_frame.iso, "ISO speed")
    hdr["GAIN"] = (raw_frame.iso, "Effective gain (ISO)")
    hdr["CALSTAT"] = (calstat, "Calibration status")
    hdr["BUNIT"] = ("adu", "Data unit")

    hdu.writeto(str(output_path), overwrite=True)
    return output_path


def load_fits(path: str | Path) -> CCDData:
    """Load a FITS file into a CCDData object with ADU units."""
    return CCDData.read(str(path), unit=u.adu)


def save_ccddata(ccd: CCDData, output_path: str | Path) -> Path:
    """Write a CCDData object back to FITS, preserving its header."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ccd.write(str(output_path), overwrite=True)
    return output_path
