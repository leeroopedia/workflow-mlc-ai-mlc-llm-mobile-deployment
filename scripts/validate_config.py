#!/usr/bin/env python3
"""
Validate an mlc-package-config.json file.

Checks the configuration against the expected schema and reports
any errors or warnings before running the full packaging pipeline.

Usage:
    python scripts/validate_config.py config/examples/ios_single_model.json
    python scripts/validate_config.py config/examples/android_multi_model.json
"""

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from packaging.config_parser import parse_package_config, validate_package_config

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
        "config",
        type=Path,
        help="Path to mlc-package-config.json",
    )
    args = parser.parse_args()

    try:
        config = parse_package_config(args.config)
    except FileNotFoundError as e:
        logger.error("File not found: %s", e)
        sys.exit(1)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON: %s", e)
        sys.exit(1)

    errors = validate_package_config(config)

    if errors:
        logger.error("Validation failed with %d error(s):", len(errors))
        for err in errors:
            logger.error("  - %s", err)
        sys.exit(1)

    # Print summary
    device = config.get("device", "unknown")
    models = config.get("model_list", [])
    logger.info("Configuration is valid!")
    logger.info("  Platform: %s", device)
    logger.info("  Models: %d", len(models))
    for i, model in enumerate(models):
        bundle_str = "bundled" if model.get("bundle_weight") else "downloaded at runtime"
        vram_gb = model.get("estimated_vram_bytes", 0) / 1e9
        logger.info(
            "  [%d] %s (%.1f GB VRAM, %s)",
            i + 1,
            model.get("model_id", "?"),
            vram_gb,
            bundle_str,
        )


if __name__ == "__main__":
    main()
