from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Optional

import click

from .agent import run_agent
from .config import CriteriaConfig, load_criteria_config


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def resolve_cookie(env_cookie: Optional[str], cli_cookie: Optional[str]) -> str:
    cookie = cli_cookie or env_cookie
    if not cookie:
        raise click.ClickException(
            "LinkedIn session cookie not provided. Use --cookie or set LINKEDIN_LI_AT."
        )
    return cookie


def override_dry_run(config: CriteriaConfig, dry_run_override: Optional[bool]) -> CriteriaConfig:
    if dry_run_override is None:
        return config
    return config.model_copy(update={"dry_run": dry_run_override})


@click.command()
@click.option(
    "--config",
    "config_path",
    default="config/criteria.example.yaml",
    show_default=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to the YAML file describing your decision rules.",
)
@click.option(
    "--cookie",
    "session_cookie",
    default=None,
    help="LinkedIn li_at session cookie used for authentication.",
)
@click.option("--headless/--no-headless", default=True, show_default=True)
@click.option("--dry-run/--apply", default=None, help="Override dry_run setting from config")
@click.option("--verbose", is_flag=True, default=False, help="Enable debug logging")
def main(
    config_path: Path,
    session_cookie: Optional[str],
    headless: bool,
    dry_run: Optional[bool],
    verbose: bool,
) -> None:
    """Run the LinkedIn connection request management agent once."""

    configure_logging(verbose)
    config = load_criteria_config(config_path)
    config = override_dry_run(config, dry_run)

    cookie = resolve_cookie(os.getenv("LINKEDIN_LI_AT"), session_cookie)

    try:
        asyncio.run(run_agent(config=config, session_cookie=cookie, headless=headless))
    except KeyboardInterrupt:
        raise click.Abort() from None


if __name__ == "__main__":
    main()
