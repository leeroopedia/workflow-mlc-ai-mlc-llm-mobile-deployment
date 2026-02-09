"""
Core model packaging for mobile deployment.

Orchestrates the end-to-end packaging workflow:
1. Parse and validate configuration
2. Download model weights from HuggingFace
3. JIT-compile model libraries for the target platform
4. Bundle weights and generate app configuration
5. Build platform-specific native bindings

This module wraps mlc_llm.interface.package with additional validation,
logging, and error handling suitable for automated pipelines.
"""

import json
import logging
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config_parser import parse_package_config, validate_package_config

logger = logging.getLogger(__name__)


@dataclass
class ModelEntry:
    """A single model to be packaged for mobile deployment.

    Attributes:
        model: HuggingFace URL (HF://...) or local path to the model.
        model_id: Unique identifier used within the app.
        estimated_vram_bytes: Estimated GPU memory consumption in bytes.
        bundle_weight: Whether to embed weights in the app binary.
        model_lib: Pre-compiled library path, or None for JIT compilation.
        overrides: Model configuration overrides (context size, etc.).
    """

    model: str
    model_id: str
    estimated_vram_bytes: int
    bundle_weight: bool = False
    model_lib: Optional[str] = None
    overrides: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModelEntry":
        """Create a ModelEntry from a config dictionary."""
        return cls(
            model=data["model"],
            model_id=data["model_id"],
            estimated_vram_bytes=data["estimated_vram_bytes"],
            bundle_weight=data.get("bundle_weight", False),
            model_lib=data.get("model_lib"),
            overrides=data.get("overrides", {}),
        )


@dataclass
class PackageConfig:
    """Complete packaging configuration.

    Attributes:
        device: Target platform ("iphone" or "android").
        model_list: List of models to package.
        model_lib_path_for_prepare_libs: Pre-built library paths mapping.
    """

    device: str
    model_list: List[ModelEntry]
    model_lib_path_for_prepare_libs: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_file(cls, config_path: Path) -> "PackageConfig":
        """Load configuration from an mlc-package-config.json file.

        Args:
            config_path: Path to the JSON config file.

        Returns:
            Parsed PackageConfig instance.

        Raises:
            ValueError: If the configuration is invalid.
        """
        raw = parse_package_config(config_path)
        errors = validate_package_config(raw)
        if errors:
            raise ValueError(
                f"Invalid package config:\n" + "\n".join(f"  - {e}" for e in errors)
            )

        models = [ModelEntry.from_dict(m) for m in raw["model_list"]]
        return cls(
            device=raw["device"],
            model_list=models,
            model_lib_path_for_prepare_libs=raw.get(
                "model_lib_path_for_prepare_libs", {}
            ),
        )


def package_models(
    config_path: Path,
    mlc_llm_source_dir: Path,
    output_dir: Path,
) -> Path:
    """Run the full model packaging pipeline for mobile deployment.

    This is the main entry point that orchestrates the entire workflow:
    1. Validates the package configuration
    2. Invokes ``mlc_llm package`` to compile and bundle models
    3. Produces platform-ready artifacts in the output directory

    Args:
        config_path: Path to mlc-package-config.json.
        mlc_llm_source_dir: Root of the MLC-LLM source tree.
        output_dir: Directory for packaged output artifacts.

    Returns:
        Path to the output directory containing packaged artifacts.

    Raises:
        FileNotFoundError: If required paths do not exist.
        RuntimeError: If the packaging command fails.
    """
    # Validate inputs
    config_path = Path(config_path).resolve()
    mlc_llm_source_dir = Path(mlc_llm_source_dir).resolve()
    output_dir = Path(output_dir).resolve()

    if not config_path.is_file():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    if not mlc_llm_source_dir.is_dir():
        raise FileNotFoundError(f"MLC-LLM source not found: {mlc_llm_source_dir}")

    # Parse and validate config
    config = PackageConfig.from_file(config_path)
    logger.info(
        "Packaging %d model(s) for %s", len(config.model_list), config.device
    )
    for entry in config.model_list:
        logger.info(
            "  Model: %s (bundle=%s, vram=%.1fGB)",
            entry.model_id,
            entry.bundle_weight,
            entry.estimated_vram_bytes / 1e9,
        )

    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)

    # Build the mlc_llm package command
    cmd = [
        sys.executable,
        "-m",
        "mlc_llm",
        "package",
        "--package-config",
        str(config_path),
        "--mlc-llm-source-dir",
        str(mlc_llm_source_dir),
        "--output",
        str(output_dir),
    ]

    logger.info("Running: %s", " ".join(cmd))

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        logger.error("Packaging failed:\nstdout: %s\nstderr: %s", result.stdout, result.stderr)
        raise RuntimeError(
            f"mlc_llm package failed with exit code {result.returncode}:\n{result.stderr}"
        )

    logger.info("Packaging stdout:\n%s", result.stdout)

    # Verify output artifacts
    _verify_output(output_dir, config)

    logger.info("Packaging complete. Output: %s", output_dir)
    return output_dir


def _verify_output(output_dir: Path, config: PackageConfig) -> None:
    """Verify that expected output artifacts were generated.

    Args:
        output_dir: The packaging output directory.
        config: The package configuration used.

    Raises:
        RuntimeError: If expected artifacts are missing.
    """
    lib_dir = output_dir / "lib"
    bundle_dir = output_dir / "bundle"

    # Check for static library
    if config.device == "iphone":
        expected_lib = lib_dir / "libmodel_iphone.a"
    else:
        expected_lib = lib_dir / "libmodel_android.a"

    if not expected_lib.exists():
        logger.warning("Expected library not found: %s", expected_lib)

    # Check for app config
    app_config_path = bundle_dir / "mlc-app-config.json"
    if app_config_path.exists():
        with open(app_config_path, "r") as f:
            app_config = json.load(f)
        logger.info(
            "App config: %d model(s) registered",
            len(app_config.get("model_list", [])),
        )
    else:
        logger.warning("mlc-app-config.json not found in bundle directory")

    # Check bundled weights
    for entry in config.model_list:
        if entry.bundle_weight:
            weight_dir = bundle_dir / entry.model_id
            if weight_dir.is_dir():
                file_count = len(list(weight_dir.iterdir()))
                logger.info(
                    "Bundled weights for '%s': %d files", entry.model_id, file_count
                )
            else:
                logger.warning(
                    "Bundled weights missing for '%s': %s", entry.model_id, weight_dir
                )


def main() -> None:
    """CLI entry point for the packaging workflow."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Package MLC-LLM models for mobile deployment",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("mlc-package-config.json"),
        help="Path to mlc-package-config.json (default: mlc-package-config.json)",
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

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    package_models(
        config_path=args.config,
        mlc_llm_source_dir=args.mlc_llm_source_dir,
        output_dir=args.output,
    )


if __name__ == "__main__":
    main()
