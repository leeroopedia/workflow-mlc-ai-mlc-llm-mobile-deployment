"""
Parse and validate mlc-package-config.json files.

This module handles reading, validating, and normalizing the package
configuration that specifies which models to deploy and how.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import jsonschema

logger = logging.getLogger(__name__)

# JSON Schema for mlc-package-config.json
PACKAGE_CONFIG_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["device", "model_list"],
    "properties": {
        "device": {
            "type": "string",
            "enum": ["iphone", "android"],
            "description": "Target mobile platform",
        },
        "model_list": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["model", "model_id", "estimated_vram_bytes"],
                "properties": {
                    "model": {
                        "type": "string",
                        "description": "HuggingFace model URL (HF://...) or local path",
                    },
                    "model_id": {
                        "type": "string",
                        "description": "Unique identifier for the model in the app",
                    },
                    "estimated_vram_bytes": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "Estimated GPU memory usage in bytes",
                    },
                    "bundle_weight": {
                        "type": "boolean",
                        "default": False,
                        "description": "Whether to bundle weights into the app binary",
                    },
                    "model_lib": {
                        "type": ["string", "null"],
                        "default": None,
                        "description": "Pre-compiled model library path (null for JIT)",
                    },
                    "overrides": {
                        "type": "object",
                        "properties": {
                            "context_window_size": {"type": "integer", "minimum": 1},
                            "prefill_chunk_size": {"type": "integer", "minimum": 1},
                            "sliding_window_size": {"type": "integer", "minimum": -1},
                            "attention_sink_size": {"type": "integer", "minimum": -1},
                        },
                        "additionalProperties": True,
                    },
                },
            },
        },
        "model_lib_path_for_prepare_libs": {
            "type": "object",
            "additionalProperties": {"type": "string"},
        },
    },
}


def parse_package_config(config_path: Path) -> Dict[str, Any]:
    """Read and parse an mlc-package-config.json file.

    Args:
        config_path: Path to the JSON configuration file.

    Returns:
        Parsed configuration dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        json.JSONDecodeError: If the file is not valid JSON.
    """
    config_path = Path(config_path)
    if not config_path.is_file():
        raise FileNotFoundError(f"Package config not found: {config_path}")

    logger.info("Reading package config: %s", config_path)
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    return config


def validate_package_config(config: Dict[str, Any]) -> List[str]:
    """Validate a package configuration against the schema.

    Args:
        config: Parsed configuration dictionary.

    Returns:
        List of validation error messages (empty if valid).
    """
    errors: List[str] = []

    try:
        jsonschema.validate(instance=config, schema=PACKAGE_CONFIG_SCHEMA)
    except jsonschema.ValidationError as e:
        errors.append(f"Schema validation error: {e.message}")
        return errors

    # Additional semantic validation
    device = config.get("device", "")
    model_ids = set()
    for i, model in enumerate(config.get("model_list", [])):
        model_id = model.get("model_id", "")

        # Check for duplicate model IDs
        if model_id in model_ids:
            errors.append(f"model_list[{i}]: Duplicate model_id '{model_id}'")
        model_ids.add(model_id)

        # Check VRAM estimate is reasonable
        vram = model.get("estimated_vram_bytes", 0)
        if vram > 16_000_000_000:
            logger.warning(
                "model_list[%d] '%s': estimated_vram_bytes=%d is very high for mobile",
                i,
                model_id,
                vram,
            )

        # Validate overrides
        overrides = model.get("overrides", {})
        ctx_size = overrides.get("context_window_size")
        if ctx_size is not None and ctx_size < 128:
            errors.append(
                f"model_list[{i}] '{model_id}': "
                f"context_window_size={ctx_size} is too small (min 128)"
            )

    logger.info(
        "Config validated: device=%s, models=%d, errors=%d",
        device,
        len(model_ids),
        len(errors),
    )
    return errors
