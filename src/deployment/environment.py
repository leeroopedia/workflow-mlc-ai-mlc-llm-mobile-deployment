"""
Build environment verification for mobile deployment.

Checks that required tools and SDKs are installed and properly
configured for iOS (Xcode, CMake, Rust) and Android (NDK, CMake, Rust, JDK).
"""

import logging
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class EnvironmentCheck:
    """Result of an environment check.

    Attributes:
        tool: Name of the tool or dependency checked.
        found: Whether the tool was found.
        version: Detected version string, if available.
        path: Path to the tool, if found.
        message: Human-readable status message.
    """

    tool: str
    found: bool
    version: Optional[str] = None
    path: Optional[str] = None
    message: str = ""


def _run_version_check(cmd: List[str]) -> Optional[str]:
    """Run a command and return its output, or None on failure."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def check_ios_environment() -> List[EnvironmentCheck]:
    """Check that the iOS build environment is properly configured.

    Verifies: macOS platform, Xcode, CMake, Rust, Git LFS.

    Returns:
        List of EnvironmentCheck results for each dependency.
    """
    checks: List[EnvironmentCheck] = []

    # macOS check
    is_macos = platform.system() == "Darwin"
    checks.append(
        EnvironmentCheck(
            tool="macOS",
            found=is_macos,
            version=platform.mac_ver()[0] if is_macos else None,
            message="macOS is required for iOS builds" if not is_macos else "OK",
        )
    )

    # Xcode
    xcode_path = shutil.which("xcodebuild")
    xcode_version = _run_version_check(["xcodebuild", "-version"]) if xcode_path else None
    checks.append(
        EnvironmentCheck(
            tool="Xcode",
            found=xcode_path is not None,
            version=xcode_version,
            path=xcode_path,
            message="Install Xcode from the Mac App Store" if not xcode_path else "OK",
        )
    )

    # CMake
    cmake_path = shutil.which("cmake")
    cmake_version = _run_version_check(["cmake", "--version"]) if cmake_path else None
    if cmake_version:
        cmake_version = cmake_version.split("\n")[0]
    checks.append(
        EnvironmentCheck(
            tool="CMake",
            found=cmake_path is not None,
            version=cmake_version,
            path=cmake_path,
            message="Install CMake: brew install cmake" if not cmake_path else "OK",
        )
    )

    # Rust
    rustc_path = shutil.which("rustc")
    rust_version = _run_version_check(["rustc", "--version"]) if rustc_path else None
    checks.append(
        EnvironmentCheck(
            tool="Rust",
            found=rustc_path is not None,
            version=rust_version,
            path=rustc_path,
            message="Install Rust: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"
            if not rustc_path
            else "OK",
        )
    )

    # Git LFS
    git_lfs_path = shutil.which("git-lfs")
    checks.append(
        EnvironmentCheck(
            tool="Git LFS",
            found=git_lfs_path is not None,
            path=git_lfs_path,
            message="Install Git LFS: brew install git-lfs" if not git_lfs_path else "OK",
        )
    )

    return checks


def check_android_environment() -> List[EnvironmentCheck]:
    """Check that the Android build environment is properly configured.

    Verifies: Android NDK, CMake, Rust, JDK 17+, ADB.

    Returns:
        List of EnvironmentCheck results for each dependency.
    """
    checks: List[EnvironmentCheck] = []

    # Android NDK
    ndk_path = os.environ.get("ANDROID_NDK")
    ndk_found = ndk_path is not None and Path(ndk_path).is_dir()
    checks.append(
        EnvironmentCheck(
            tool="Android NDK",
            found=ndk_found,
            path=ndk_path,
            message="Set ANDROID_NDK environment variable to NDK path" if not ndk_found else "OK",
        )
    )

    # CMake
    cmake_path = shutil.which("cmake")
    cmake_version = _run_version_check(["cmake", "--version"]) if cmake_path else None
    if cmake_version:
        cmake_version = cmake_version.split("\n")[0]
    checks.append(
        EnvironmentCheck(
            tool="CMake",
            found=cmake_path is not None,
            version=cmake_version,
            path=cmake_path,
            message="Install CMake via Android Studio SDK Manager" if not cmake_path else "OK",
        )
    )

    # Rust
    rustc_path = shutil.which("rustc")
    rust_version = _run_version_check(["rustc", "--version"]) if rustc_path else None
    checks.append(
        EnvironmentCheck(
            tool="Rust",
            found=rustc_path is not None,
            version=rust_version,
            path=rustc_path,
            message="Install Rust: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"
            if not rustc_path
            else "OK",
        )
    )

    # Check Rust Android target
    rust_targets = _run_version_check(["rustup", "target", "list", "--installed"])
    has_android_target = rust_targets is not None and "aarch64-linux-android" in rust_targets
    checks.append(
        EnvironmentCheck(
            tool="Rust Android Target",
            found=has_android_target,
            message="Run: rustup target add aarch64-linux-android" if not has_android_target else "OK",
        )
    )

    # JDK
    java_path = shutil.which("java")
    java_version = _run_version_check(["java", "-version"]) if java_path else None
    # java -version prints to stderr
    if not java_version:
        try:
            result = subprocess.run(
                ["java", "-version"], capture_output=True, text=True, timeout=10
            )
            java_version = result.stderr.strip().split("\n")[0] if result.returncode == 0 else None
        except (FileNotFoundError, subprocess.TimeoutExpired):
            java_version = None
    checks.append(
        EnvironmentCheck(
            tool="JDK",
            found=java_path is not None,
            version=java_version,
            path=java_path,
            message="Install JDK 17+: https://adoptium.net/" if not java_path else "OK",
        )
    )

    # ADB
    adb_path = shutil.which("adb")
    checks.append(
        EnvironmentCheck(
            tool="ADB",
            found=adb_path is not None,
            path=adb_path,
            message="Install Android SDK Platform Tools" if not adb_path else "OK",
        )
    )

    return checks


def print_environment_report(checks: List[EnvironmentCheck]) -> bool:
    """Print a human-readable environment check report.

    Args:
        checks: List of EnvironmentCheck results.

    Returns:
        True if all checks passed, False otherwise.
    """
    all_passed = True
    for check in checks:
        status = "PASS" if check.found else "FAIL"
        if not check.found:
            all_passed = False
        version_str = f" ({check.version})" if check.version else ""
        logger.info("[%s] %s%s", status, check.tool, version_str)
        if not check.found:
            logger.info("       -> %s", check.message)

    return all_passed
