"""``delvara`` console entry point (owner: engine; contract ships the skeleton).

    uv run delvara analyze <folder> --out <dir>   # FR-15: findings.csv + scores.csv
    uv run delvara net                            # FR-01: interface, subnet, gateway
    uv run delvara scan --confirm                 # FR-02/FR-04: host-only live scan
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from delvara.engine.folder import analyze_folder
from delvara.scanner.guard import check_scope
from delvara.scanner.netdetect import detect_network
from delvara.scanner.nmap_runner import DEFAULT_RATE, run_live_scan

app = typer.Typer(
    name="delvara",
    help="Analyse nmap scans of your own home or small-office network.",
    no_args_is_help=True,
    add_completion=False,
)


def _default_inbox() -> Path:
    env = os.environ.get("DELVARA_INBOX_DIR")
    if env:
        return Path(env)
    # backend/delvara/cli.py -> repo root / data / inbox (bind-mounted into the api container)
    return Path(__file__).resolve().parents[2] / "data" / "inbox"


@app.command()
def analyze(
    folder: Annotated[Path, typer.Argument(help="Folder of nmap XML files.")],
    out: Annotated[Path, typer.Option(help="Where findings.csv and scores.csv go.")] = Path("out"),
) -> None:
    """Analyse every XML file in FOLDER and write findings.csv and scores.csv (FR-15)."""
    results = analyze_folder(folder, out)
    typer.echo(f"{len(results)} files analysed -> {out}/findings.csv, {out}/scores.csv")


@app.command()
def net() -> None:
    """Print the connected interface, subnet and gateway (FR-01)."""
    info = detect_network()
    typer.echo(f"interface: {info.interface}")
    typer.echo(f"ip:        {info.ip}")
    typer.echo(f"subnet:    {info.cidr}")
    typer.echo(f"gateway:   {info.gateway or '-'}")


@app.command()
def scan(
    confirm: Annotated[
        bool, typer.Option("--confirm", help="Required: confirm this is your own network.")
    ] = False,
    target: Annotated[
        str | None, typer.Option(help="Target inside the connected subnet (default: the subnet).")
    ] = None,
    rate: Annotated[int, typer.Option(help="nmap --max-rate.")] = DEFAULT_RATE,
    inbox: Annotated[Path | None, typer.Option(help="Output folder for the XML.")] = None,
) -> None:
    """Scan the connected subnet only; refuses anything outside it (FR-02, FR-04)."""
    info = detect_network()
    target = target or info.cidr
    decision = check_scope(target, [info.cidr])
    if not decision.allowed:
        typer.echo(f"REFUSED: {decision.reason_en}\nREFUZAT: {decision.reason_ro}", err=True)
        raise typer.Exit(code=2)
    out_dir = inbox or _default_inbox()
    out_xml = out_dir / f"scan_{datetime.now():%Y%m%d_%H%M%S}.xml"
    written = run_live_scan(target, out_xml, confirm=confirm, rate=rate)
    typer.echo(f"scan written to {written}")


if __name__ == "__main__":
    app()
