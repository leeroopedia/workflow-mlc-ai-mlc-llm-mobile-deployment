"""
Android native library builder and device deployment.

Wraps the android/mlc4j/prepare_libs.py script to build JNI
bindings and runtime libraries, and the bundle_weight.py script
to deploy model weights to connected Android devices via ADB.
"""

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def build_android_libs(
    mlc_llm_source_dir: Path,
    android_ndk: Optional[Path] = None,
) -> Path:
    """Build Android JNI libraries for MLC-LLM.

    Executes the ``android/mlc4j/prepare_libs.py`` script which
    configures CMake with the Android NDK toolchain and builds
    the TVM4J runtime with OpenCL support.

    Args:
        mlc_llm_source_dir: Root of the MLC-LLM source tree.
        android_ndk: Path to the Android NDK. If None, reads from
            the ANDROID_NDK environment variable.

    Returns:
        Path to the build output directory containing JNI libraries.

    Raises:
        FileNotFoundError: If the build script or NDK is not found.
        RuntimeError: If the build fails.
    """
    mlc_llm_source_dir = Path(mlc_llm_source_dir).resolve()
    script_path = mlc_llm_source_dir / "android" / "mlc4j" / "prepare_libs.py"

    if not script_path.is_file():
        raise FileNotFoundError(f"Android build script not found: {script_path}")

    # Resolve NDK path
    if android_ndk is None:
        ndk_env = os.environ.get("ANDROID_NDK")
        if not ndk_env:
            raise FileNotFoundError(
                "Android NDK not found. Set the ANDROID_NDK environment variable "
                "or pass android_ndk parameter."
            )
        android_ndk = Path(ndk_env)

    if not android_ndk.is_dir():
        raise FileNotFoundError(f"Android NDK directory not found: {android_ndk}")

    # Set up Rust Android target
    logger.info("Adding Rust target: aarch64-linux-android")
    subprocess.run(
        ["rustup", "target", "add", "aarch64-linux-android"],
        check=True,
        capture_output=True,
    )

    # Build command
    cmd = [
        sys.executable,
        str(script_path),
        "--mlc-llm-source-dir",
        str(mlc_llm_source_dir),
    ]

    env = os.environ.copy()
    env["ANDROID_NDK"] = str(android_ndk)

    logger.info("Building Android libraries with NDK: %s", android_ndk)
    logger.info("Running: %s", " ".join(cmd))

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(mlc_llm_source_dir),
    )

    if result.returncode != 0:
        logger.error("Android build failed:\n%s", result.stderr)
        raise RuntimeError(
            f"Android library build failed (exit code {result.returncode}):\n{result.stderr}"
        )

    output_dir = mlc_llm_source_dir / "build" / "output"
    logger.info("Android build complete. Output: %s", output_dir)
    return output_dir


def deploy_weights_to_device(
    apk_path: Path,
    package_output_path: Path,
    device_serial: Optional[str] = None,
) -> None:
    """Install the app and push model weights to an Android device via ADB.

    This replicates the functionality of the ``bundle_weight.py`` script
    from the MLC-LLM Android demo app.

    Args:
        apk_path: Path to the built APK file.
        package_output_path: Path to the packaging output directory
            (containing bundle/ with weight files).
        device_serial: Optional ADB device serial number. If None,
            uses the default connected device.

    Raises:
        FileNotFoundError: If the APK or weight directory doesn't exist.
        RuntimeError: If ADB commands fail.
    """
    apk_path = Path(apk_path).resolve()
    package_output_path = Path(package_output_path).resolve()

    if not apk_path.is_file():
        raise FileNotFoundError(f"APK not found: {apk_path}")

    bundle_dir = package_output_path / "bundle"
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    adb_base = ["adb"]
    if device_serial:
        adb_base = ["adb", "-s", device_serial]

    # Install APK
    logger.info("Installing APK: %s", apk_path)
    result = subprocess.run(
        adb_base + ["install", str(apk_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"APK installation failed:\n{result.stderr}")

    # Create target directory on device
    device_weight_dir = "/storage/emulated/0/Android/data/ai.mlc.mlcchat/files/"
    logger.info("Creating device directory: %s", device_weight_dir)
    subprocess.run(
        adb_base + ["shell", "mkdir", "-p", device_weight_dir],
        check=True,
    )

    # Push weight files
    for model_dir in bundle_dir.iterdir():
        if not model_dir.is_dir() or model_dir.name == "mlc-app-config.json":
            continue

        logger.info("Pushing weights for model: %s", model_dir.name)
        for weight_file in model_dir.iterdir():
            if weight_file.is_file():
                tmp_path = f"/data/local/tmp/{weight_file.name}"
                target_path = f"{device_weight_dir}{model_dir.name}/{weight_file.name}"

                # Push to temp location first (avoids permission issues)
                subprocess.run(
                    adb_base + ["push", str(weight_file), tmp_path],
                    check=True,
                    capture_output=True,
                )
                # Move to final location
                subprocess.run(
                    adb_base + ["shell", "mv", tmp_path, target_path],
                    check=True,
                    capture_output=True,
                )

    logger.info("Weight deployment complete")
