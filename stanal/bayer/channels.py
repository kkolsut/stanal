"""Split a raw RGGB Bayer array into R, G (averaged), B half-resolution planes."""

from __future__ import annotations

import numpy as np

from stanal.io.raw_reader import RawFrame

CHANNELS = ("R", "G", "B")


def extract_channels(frame: RawFrame) -> dict[str, np.ndarray]:
    """Return {'R': ..., 'G': ..., 'B': ...} half-resolution float32 arrays.

    Canon CR2 RGGB layout (2×2 cell):
        R  G1
        G2  B

    G is the pixel-wise mean of G1 and G2, preserving spatial alignment with R and B.
    All output arrays are float32 at shape (H/2, W/2).
    """
    if frame.bayer_pattern != "RGGB":
        raise ValueError(
            f"Expected RGGB Bayer pattern, got '{frame.bayer_pattern}'. "
            "Only Canon RGGB is supported in this version."
        )
    return _split_rggb(frame.data)


def extract_channels_from_array(
    data: np.ndarray, bayer_pattern: str = "RGGB"
) -> dict[str, np.ndarray]:
    """Split a raw Bayer array directly (used when no RawFrame wrapper is available)."""
    if bayer_pattern != "RGGB":
        raise ValueError(f"Unsupported Bayer pattern: {bayer_pattern}")
    return _split_rggb(data)


def _split_rggb(data: np.ndarray) -> dict[str, np.ndarray]:
    r_plane = data[0::2, 0::2].astype(np.float32)
    g1_plane = data[0::2, 1::2].astype(np.float32)
    g2_plane = data[1::2, 0::2].astype(np.float32)
    b_plane = data[1::2, 1::2].astype(np.float32)
    g_plane = (g1_plane + g2_plane) / 2.0
    return {"R": r_plane, "G": g_plane, "B": b_plane}
