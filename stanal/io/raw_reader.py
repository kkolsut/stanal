"""Read Canon CR2 (and other rawpy-supported) RAW files into a numpy Bayer array."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rawpy


@dataclass
class RawFrame:
    data: np.ndarray       # uint16 2-D Bayer array (height × width)
    camera: str            # e.g. "Canon EOS 600D"
    iso: int               # ISO speed
    exptime: float         # exposure time in seconds
    date_obs: str          # ISO-8601 string, e.g. "2024-07-15T22:03:11.000"
    bayer_pattern: str     # e.g. "RGGB"


def read_cr2(path: str | Path) -> RawFrame:
    """Read a RAW file and return the unprocessed Bayer array plus EXIF metadata.

    No demosaicing is performed — the returned array is the raw sensor data
    suitable for manual channel splitting.
    """
    with rawpy.imread(str(path)) as raw:
        # raw_image_visible excludes black-border pixels added by the sensor
        data = raw.raw_image_visible.copy()

        meta = raw.metadata
        camera = f"{meta.make} {meta.model}".strip()
        iso = int(meta.iso_speed) if meta.iso_speed else 0
        exptime = float(meta.shutter) if meta.shutter else 0.0

        if meta.timestamp:
            date_obs = datetime.datetime.fromtimestamp(
                meta.timestamp, tz=datetime.timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%S.000")
        else:
            date_obs = "1970-01-01T00:00:00.000"

        # raw_pattern is a 2×2 array of indices into color_desc (e.g. b'RGBG')
        # Map the index pattern to a 4-char string like "RGGB"
        color_desc = raw.color_desc.decode("ascii")
        pattern_indices = raw.raw_pattern.flatten().tolist()
        bayer_pattern = "".join(color_desc[i] for i in pattern_indices)
        # Normalise Canon's "RGBG" descriptor → "RGGB" in Bayer order
        if bayer_pattern == "RGBG":
            bayer_pattern = "RGGB"

    return RawFrame(
        data=data,
        camera=camera,
        iso=iso,
        exptime=exptime,
        date_obs=date_obs,
        bayer_pattern=bayer_pattern,
    )
