"""
Model weight downloading and caching.

Handles downloading pre-quantized MLC-LLM models from HuggingFace
and caching them locally to avoid redundant downloads.
"""

import logging
import os
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def get_model_path(model: str) -> Path:
    """Resolve a model reference to a local directory path.

    If the model is already a local path, returns it directly.
    If it's a HuggingFace URL (``HF://...``), downloads it first.

    Args:
        model: A local path or HuggingFace URL (e.g., ``HF://mlc-ai/Llama-3-8B-q4f16_1-MLC``).

    Returns:
        Path to the local model directory.

    Raises:
        FileNotFoundError: If a local path doesn't exist.
        RuntimeError: If download fails.
    """
    if model.startswith("HF://") or model.startswith("https://huggingface.co/"):
        return download_model(model)

    local_path = Path(model)
    if local_path.is_dir():
        return local_path.resolve()

    raise FileNotFoundError(f"Model not found: {model}")


def download_model(
    model_url: str,
    cache_dir: Optional[Path] = None,
    force: bool = False,
) -> Path:
    """Download a model from HuggingFace to the local cache.

    Uses ``mlc_llm`` download utilities or git-lfs clone to fetch
    pre-quantized model weights.

    Args:
        model_url: HuggingFace model URL (``HF://org/model`` format).
        cache_dir: Local cache directory. Defaults to
            ``$MLC_LLM_HOME/model_weights`` or ``~/.cache/mlc_llm/model_weights``.
        force: If True, re-download even if cached.

    Returns:
        Path to the cached model directory.

    Raises:
        RuntimeError: If the download fails.
    """
    if cache_dir is None:
        mlc_home = os.environ.get(
            "MLC_LLM_HOME", str(Path.home() / ".cache" / "mlc_llm")
        )
        cache_dir = Path(mlc_home) / "model_weights"

    cache_dir.mkdir(parents=True, exist_ok=True)

    # Parse HuggingFace URL
    if model_url.startswith("HF://"):
        repo_id = model_url[5:]  # Remove "HF://" prefix
    elif model_url.startswith("https://huggingface.co/"):
        repo_id = model_url.replace("https://huggingface.co/", "")
    else:
        repo_id = model_url

    # Clean repo_id for directory name
    model_name = repo_id.replace("/", "_")
    target_dir = cache_dir / model_name

    if target_dir.is_dir() and not force:
        config_file = target_dir / "mlc-chat-config.json"
        if config_file.is_file():
            logger.info("Using cached model: %s", target_dir)
            return target_dir

    # Download via git clone with LFS
    hf_url = f"https://huggingface.co/{repo_id}"
    logger.info("Downloading model from %s", hf_url)

    cmd = [
        "git",
        "clone",
        "--depth",
        "1",
        hf_url,
        str(target_dir),
    ]

    # Remove existing directory if force re-download
    if target_dir.exists() and force:
        import shutil
        shutil.rmtree(target_dir)

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        raise RuntimeError(
            f"Failed to download model from {hf_url}:\n{result.stderr}"
        )

    # Verify download
    config_file = target_dir / "mlc-chat-config.json"
    if not config_file.is_file():
        logger.warning(
            "Downloaded model at %s does not contain mlc-chat-config.json", target_dir
        )

    logger.info("Model downloaded to: %s", target_dir)
    return target_dir
