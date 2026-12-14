"""Command-line entry points for the scheduled job and local OAuth setup."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from .auth_setup import main as auth_setup_main
from .cache import CacheError, FileCache
from .config import ConfigurationError, load_settings
from .generator import PlaylistGenerator
from .spotify import SpotifyClient, SpotifyError


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "auth-setup":
        return auth_setup_main(args[1:])
    if args and args[0] in {"-h", "--help"}:
        parser = argparse.ArgumentParser(description="Run the headless Spotify liked-songs playlist job")
        parser.add_argument(
            "command",
            nargs="?",
            choices=("auth-setup",),
            help="run 'auth-setup' to authorize once on a local computer",
        )
        parser.print_help()
        return 0
    if args:
        print(f"Unexpected argument: {args[0]}. Use --help for usage.", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    try:
        settings = load_settings()
        cache = FileCache(settings.cache_dir)
        cache.prepare()
        with SpotifyClient(settings) as spotify:
            PlaylistGenerator(settings, spotify, cache).run()
        return 0
    except (ConfigurationError, CacheError, SpotifyError) as exc:
        logger.error("Job failed: %s", exc)
        return 1
    except Exception:  # noqa: BLE001 - redact unexpected exception details to avoid leaking secrets
        # Avoid printing local variables/HTTP request bodies, which could contain secrets.
        logger.error("Job failed unexpectedly; inspect the non-sensitive progress logs and retry.")
        return 1
