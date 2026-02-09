"""
iOS native library builder.

Wraps the ios/prepare_libs.sh script to build static libraries
for iOS device or simulator targets using Metal GPU acceleration.
"""

import logging
import subprocess
from pathlib import Path
from typing import Literal, Optional

logger = logging.getLogger(__name__)


def build_ios_libs(
    mlc_llm_source_dir: Path,
    target: Literal["device", "simulator"] = "device",
    arch: Literal["arm64", "x86_64"] = "arm64",
) -> Path:
    """Build iOS static libraries for MLC-LLM.

    Executes the ``ios/prepare_libs.sh`` script which configures and
    builds the TVM runtime and MLC-LLM engine as static libraries
    for the iOS platform with Metal GPU support.

    Args:
        mlc_llm_source_dir: Root of the MLC-LLM source tree.
        target: Build for physical "device" or "simulator".
        arch: Target architecture ("arm64" for device/Apple Silicon sim,
            "x86_64" for Intel sim).

    Returns:
        Path to the build output directory containing static libraries.

    Raises:
        FileNotFoundError: If the build script is not found.
        RuntimeError: If the build fails.
    """
    mlc_llm_source_dir = Path(mlc_llm_source_dir).resolve()
    script_path = mlc_llm_source_dir / "ios" / "prepare_libs.sh"

    if not script_path.is_file():
        raise FileNotFoundError(f"iOS build script not found: {script_path}")

    # Set up Rust targets
    if target == "simulator":
        if arch == "arm64":
            rust_target = "aarch64-apple-ios-sim"
        else:
            rust_target = "x86_64-apple-ios"
    else:
        rust_target = "aarch64-apple-ios"

    logger.info("Adding Rust target: %s", rust_target)
    subprocess.run(
        ["rustup", "target", "add", rust_target],
        check=True,
        capture_output=True,
    )

    # Build command
    cmd = ["bash", str(script_path)]
    if target == "simulator":
        cmd.append("--simulator")
    cmd.extend(["--arch", arch])

    env_vars = {
        "MLC_LLM_SOURCE_DIR": str(mlc_llm_source_dir),
    }

    logger.info("Building iOS libraries: target=%s, arch=%s", target, arch)
    logger.info("Running: %s", " ".join(cmd))

    import os

    env = os.environ.copy()
    env.update(env_vars)

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(mlc_llm_source_dir),
    )

    if result.returncode != 0:
        logger.error("iOS build failed:\n%s", result.stderr)
        raise RuntimeError(
            f"iOS library build failed (exit code {result.returncode}):\n{result.stderr}"
        )

    build_dir = mlc_llm_source_dir / "build" / "lib"
    logger.info("iOS build complete. Output: %s", build_dir)
    return build_dir
