"""Tests for the package configuration parser and validator."""

import json
import tempfile
from pathlib import Path

import pytest

from packaging.config_parser import parse_package_config, validate_package_config


@pytest.fixture
def valid_ios_config():
    """A valid iOS package configuration."""
    return {
        "device": "iphone",
        "model_list": [
            {
                "model": "HF://mlc-ai/Llama-3.2-3B-Instruct-q4f16_1-MLC",
                "model_id": "Llama-3.2-3B-Instruct-q4f16_1-MLC",
                "estimated_vram_bytes": 3000000000,
                "bundle_weight": True,
                "overrides": {
                    "prefill_chunk_size": 128,
                    "context_window_size": 2048,
                },
            }
        ],
    }


@pytest.fixture
def valid_android_config():
    """A valid Android package configuration."""
    return {
        "device": "android",
        "model_list": [
            {
                "model": "HF://mlc-ai/Qwen3-0.6B-q0f16-MLC",
                "model_id": "Qwen3-0.6B-q0f16-MLC",
                "estimated_vram_bytes": 1500000000,
            },
            {
                "model": "HF://mlc-ai/Gemma-2-2b-it-q4f16_1-MLC",
                "model_id": "Gemma-2-2b-it-q4f16_1-MLC",
                "estimated_vram_bytes": 3000000000,
            },
        ],
    }


def _write_config(config: dict) -> Path:
    """Write a config dict to a temporary file and return the path."""
    f = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False
    )
    json.dump(config, f)
    f.close()
    return Path(f.name)


class TestParsePackageConfig:
    def test_valid_config(self, valid_ios_config):
        path = _write_config(valid_ios_config)
        result = parse_package_config(path)
        assert result["device"] == "iphone"
        assert len(result["model_list"]) == 1

    def test_missing_file(self):
        with pytest.raises(FileNotFoundError):
            parse_package_config(Path("/nonexistent/config.json"))

    def test_invalid_json(self, tmp_path):
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("not valid json {{{")
        with pytest.raises(json.JSONDecodeError):
            parse_package_config(bad_file)


class TestValidatePackageConfig:
    def test_valid_ios(self, valid_ios_config):
        errors = validate_package_config(valid_ios_config)
        assert errors == []

    def test_valid_android(self, valid_android_config):
        errors = validate_package_config(valid_android_config)
        assert errors == []

    def test_invalid_device(self):
        config = {
            "device": "windows",
            "model_list": [
                {
                    "model": "HF://mlc-ai/test",
                    "model_id": "test",
                    "estimated_vram_bytes": 1000,
                }
            ],
        }
        errors = validate_package_config(config)
        assert len(errors) > 0

    def test_missing_model_list(self):
        config = {"device": "iphone"}
        errors = validate_package_config(config)
        assert len(errors) > 0

    def test_duplicate_model_ids(self):
        config = {
            "device": "android",
            "model_list": [
                {
                    "model": "HF://mlc-ai/model1",
                    "model_id": "same-id",
                    "estimated_vram_bytes": 1000,
                },
                {
                    "model": "HF://mlc-ai/model2",
                    "model_id": "same-id",
                    "estimated_vram_bytes": 2000,
                },
            ],
        }
        errors = validate_package_config(config)
        assert any("Duplicate" in e for e in errors)

    def test_small_context_window(self):
        config = {
            "device": "iphone",
            "model_list": [
                {
                    "model": "HF://mlc-ai/test",
                    "model_id": "test",
                    "estimated_vram_bytes": 1000,
                    "overrides": {"context_window_size": 32},
                }
            ],
        }
        errors = validate_package_config(config)
        assert any("context_window_size" in e for e in errors)

    def test_empty_model_list(self):
        config = {"device": "android", "model_list": []}
        errors = validate_package_config(config)
        assert len(errors) > 0
