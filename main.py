"""Entry point for Ecosystem: The Survival Experiment."""
from __future__ import annotations

import argparse
from ecosystem.ui import EcosystemApp


def _parse_size(raw: str | None) -> tuple[int, int] | None:
    if not raw:
        return None
    parts = raw.lower().replace("×", "x").split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("Expected WxH (e.g. 1366x768)")
    w, h = int(parts[0]), int(parts[1])
    if w < 800 or h < 600:
        raise argparse.ArgumentTypeError("Minimum supported resolution is 800x600")
    return (w, h)


def main() -> None:
    parser = argparse.ArgumentParser(description="ECOSYSTEM: The Survival Experiment")
    parser.add_argument(
        "--size",
        type=_parse_size,
        default=None,
        help="Optional fixed window resolution (e.g. 1280x720, 1366x768, 1600x900, 1920x1080)",
    )
    args = parser.parse_args()
    EcosystemApp(size=args.size).run()


if __name__ == "__main__":
    main()
