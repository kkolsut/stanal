"""stanal CLI — Stage 1: calibration master builder and frame reducer."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer(
    name="stanal",
    help="DSLR Astronomical Photometry & Variable Star Analysis Pipeline",
    add_completion=False,
)

MethodArg = Annotated[
    str,
    typer.Option(help="Stacking method: median | mean | sigma_clip | sum"),
]

VALID_METHODS = {"median", "mean", "sigma_clip", "sum"}


def _check_method(name: str, value: str) -> None:
    if value not in VALID_METHODS:
        typer.echo(f"Error: --{name} must be one of {sorted(VALID_METHODS)}", err=True)
        raise typer.Exit(1)


@app.command()
def calibrate(
    bias: Annotated[Path, typer.Option("--bias", help="Directory of bias CR2 frames")],
    dark: Annotated[Path, typer.Option("--dark", help="Directory of dark CR2 frames")],
    flat: Annotated[Path, typer.Option("--flat", help="Directory of flat CR2 frames")],
    out: Annotated[Path, typer.Option("--out", help="Output directory for master FITS")],
    bias_method: MethodArg = "median",
    dark_method: MethodArg = "median",
    flat_method: MethodArg = "median",
) -> None:
    """Build master bias, dark, and flat calibration frames from CR2 directories."""
    for flag, val in [
        ("bias-method", bias_method),
        ("dark-method", dark_method),
        ("flat-method", flat_method),
    ]:
        _check_method(flag, val)

    for label, path in [("--bias", bias), ("--dark", dark), ("--flat", flat)]:
        if not path.is_dir():
            typer.echo(f"Error: {label} path is not a directory: {path}", err=True)
            raise typer.Exit(1)

    # Import here so startup stays fast
    from stanal.calibration.master import build_masters  # noqa: PLC0415

    typer.echo(f"Building masters → {out}")
    build_masters(
        bias_dir=bias,
        dark_dir=dark,
        flat_dir=flat,
        out_dir=out,
        bias_method=bias_method,  # type: ignore[arg-type]
        dark_method=dark_method,  # type: ignore[arg-type]
        flat_method=flat_method,  # type: ignore[arg-type]
    )
    typer.echo("Done.")


@app.command()
def reduce(
    frame: Annotated[Path, typer.Argument(help="CR2 science frame to reduce")],
    masters: Annotated[
        Path, typer.Option("--masters", help="Directory containing master FITS files")
    ],
    out: Annotated[
        Path, typer.Option("--out", help="Output directory for calibrated FITS")
    ],
) -> None:
    """Reduce a single CR2 science frame using pre-built master calibration files."""
    if not frame.exists():
        typer.echo(f"Error: frame not found: {frame}", err=True)
        raise typer.Exit(1)
    if not masters.is_dir():
        typer.echo(f"Error: --masters is not a directory: {masters}", err=True)
        raise typer.Exit(1)

    from stanal.calibration.calibrate import calibrate_frame  # noqa: PLC0415

    typer.echo(f"Reducing {frame.name} → {out}")
    calibrate_frame(frame, masters, out)
    typer.echo("Done.")


if __name__ == "__main__":
    app()
