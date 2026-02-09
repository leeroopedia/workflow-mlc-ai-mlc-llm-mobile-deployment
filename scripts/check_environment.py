#!/usr/bin/env python3
"""
Check build environment for mobile deployment.

Verifies that all required tools and SDKs are installed for the
target platform (iOS or Android).

Usage:
    python scripts/check_environment.py --platform ios
    python scripts/check_environment.py --platform android
    python scripts/check_environment.py --platform both
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deployment.environment import (
    check_android_environment,
    check_ios_environment,
    print_environment_report,
)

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
        "--platform",
        choices=["ios", "android", "both"],
        default="both",
        help="Platform to check (default: both)",
    )
    args = parser.parse_args()

    all_passed = True

    if args.platform in ("ios", "both"):
        logger.info("=== iOS Environment Check ===")
        ios_checks = check_ios_environment()
        if not print_environment_report(ios_checks):
            all_passed = False
        logger.info("")

    if args.platform in ("android", "both"):
        logger.info("=== Android Environment Check ===")
        android_checks = check_android_environment()
        if not print_environment_report(android_checks):
            all_passed = False
        logger.info("")

    if all_passed:
        logger.info("All environment checks passed!")
    else:
        logger.warning("Some checks failed. See above for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
