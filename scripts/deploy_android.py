#!/usr/bin/env python3
"""
Deploy model weights to a connected Android device via ADB.

After building the Android app and packaging model weights, use this
script to install the APK and push weights to the device.

Usage:
    python scripts/deploy_android.py \\
        --apk path/to/app-release.apk \\
        --weights dist/

    python scripts/deploy_android.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deployment.android_builder import deploy_weights_to_device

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
        "--apk",
        type=Path,
        required=True,
        help="Path to the built APK file",
    )
    parser.add_argument(
        "--weights",
        type=Path,
        default=Path("dist"),
        help="Path to the packaging output directory (default: dist)",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="ADB device serial number (optional, uses default device)",
    )
    args = parser.parse_args()

    logger.info("Starting Android deployment...")

    try:
        deploy_weights_to_device(
            apk_path=args.apk,
            package_output_path=args.weights,
            device_serial=args.device,
        )
        logger.info("Deployment complete!")
    except Exception as e:
        logger.error("Deployment failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
