#!/usr/bin/env python3
"""
Package MLC-LLM models for mobile deployment.

This is the main entry point for the packaging workflow. It reads an
mlc-package-config.json file, compiles model libraries for the target
mobile platform, and produces ready-to-integrate artifacts.

Usage:
    python scripts/package.py \\
        --config config/examples/ios_single_model.json \\
        --mlc-llm-source-dir /path/to/mlc-llm \\
        --output dist

    python scripts/package.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from packaging.packager import package_models

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to mlc-package-config.json",
    )
    parser.add_argument(
        "--mlc-llm-source-dir",
        type=Path,
        required=True,
        help="Path to the MLC-LLM source directory",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("dist"),
        help="Output directory (default: dist)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info("Starting MLC-LLM Mobile Deployment packaging...")

    try:
        output = package_models(
            config_path=args.config,
            mlc_llm_source_dir=args.mlc_llm_source_dir,
            output_dir=args.output,
        )
        logger.info("Packaging complete! Artifacts at: %s", output)
    except Exception as e:
        logger.error("Packaging failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
