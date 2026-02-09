"""
JIT compilation of model libraries for mobile targets.

Compiles model architectures into platform-specific static libraries
(.tar) using the MLC-LLM compilation pipeline. Supports caching to
avoid redundant compilation and configurable compilation policies.
"""

import enum
import hashlib
import json
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class JITPolicy(enum.Enum):
    """Controls JIT compilation caching behavior.

    Attributes:
        ON: Use cached library if available, compile otherwise.
        OFF: Disable JIT compilation entirely (error if library not cached).
        READONLY: Use cache only, error if not found.
        REDO: Force recompilation regardless of cache.
    """

    ON = "ON"
    OFF = "OFF"
    READONLY = "READONLY"
    REDO = "REDO"

    @classmethod
    def from_env(cls) -> "JITPolicy":
        """Read JIT policy from MLC_JIT_POLICY environment variable."""
        value = os.environ.get("MLC_JIT_POLICY", "ON").upper()
        try:
            return cls(value)
        except ValueError:
            logger.warning(
                "Unknown MLC_JIT_POLICY='%s', defaulting to ON", value
            )
            return cls.ON


@dataclass
class JITResult:
    """Result of a JIT compilation.

    Attributes:
        model_lib_path: Path to the compiled library file (.tar for mobile).
        system_lib_prefix: Library namespace prefix for static linking.
    """

    model_lib_path: str
    system_lib_prefix: Optional[str] = None


class JITCompiler:
    """Compiles model libraries for mobile deployment targets.

    The compiler reads model configuration from mlc-chat-config.json,
    generates a deterministic cache key, and either returns a cached
    library or invokes ``mlc_llm compile`` to build a new one.

    Args:
        cache_dir: Directory for caching compiled libraries.
            Defaults to ``$MLC_LLM_HOME/model_lib`` or ``~/.cache/mlc_llm/model_lib``.
        policy: JIT caching policy. Defaults to reading from environment.
    """

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        policy: Optional[JITPolicy] = None,
    ):
        if cache_dir is None:
            mlc_home = os.environ.get("MLC_LLM_HOME", str(Path.home() / ".cache" / "mlc_llm"))
            cache_dir = Path(mlc_home) / "model_lib"
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.policy = policy or JITPolicy.from_env()

        logger.info("JIT compiler initialized: cache=%s, policy=%s", self.cache_dir, self.policy.value)

    def compile(
        self,
        model_path: Path,
        device: str,
        overrides: Optional[Dict[str, Any]] = None,
        opt: str = "O2",
        system_lib_prefix: Optional[str] = None,
    ) -> JITResult:
        """Compile a model library for the given target device.

        Args:
            model_path: Path to the model directory containing mlc-chat-config.json.
            device: Target device string ("iphone" or "android").
            overrides: Model config overrides (context_window_size, etc.).
            opt: Optimization level ("O0", "O1", "O2").
            system_lib_prefix: Library prefix for static linking.
                Auto-generated if None.

        Returns:
            JITResult with the path to the compiled library.

        Raises:
            FileNotFoundError: If model config is missing.
            RuntimeError: If compilation fails or policy disallows it.
        """
        model_path = Path(model_path).resolve()
        overrides = overrides or {}

        # Read model configuration
        config_path = model_path / "mlc-chat-config.json"
        if not config_path.is_file():
            raise FileNotFoundError(f"Model config not found: {config_path}")

        with open(config_path, "r") as f:
            config = json.load(f)

        model_type = config.get("model_type", "unknown")
        quantization = config.get("quantization", "q0f16")

        # Generate system library prefix for mobile
        if device in ("iphone", "android") and system_lib_prefix is None:
            system_lib_prefix = self._generate_prefix(model_type, quantization, config, overrides)

        # Compute cache key
        cache_key = self._compute_cache_key(config, overrides, opt, device, model_type, quantization, system_lib_prefix)
        lib_suffix = "tar" if device in ("iphone", "android") else "so"
        cached_path = self.cache_dir / f"{cache_key}.{lib_suffix}"

        # Check cache
        if cached_path.is_file() and self.policy in (JITPolicy.ON, JITPolicy.READONLY):
            logger.info("Using cached library: %s", cached_path)
            return JITResult(str(cached_path), system_lib_prefix)

        if self.policy == JITPolicy.OFF:
            raise RuntimeError(
                f"JIT compilation disabled (MLC_JIT_POLICY=OFF) and no cached library found: {cached_path}"
            )
        if self.policy == JITPolicy.READONLY:
            raise RuntimeError(
                f"JIT policy is READONLY and no cached library found: {cached_path}"
            )

        # Compile
        logger.info(
            "Compiling model library: model_type=%s, quant=%s, device=%s",
            model_type, quantization, device,
        )
        self._run_compile(model_path, device, overrides, opt, cached_path, system_lib_prefix)

        return JITResult(str(cached_path), system_lib_prefix)

    def _generate_prefix(
        self,
        model_type: str,
        quantization: str,
        config: Dict[str, Any],
        overrides: Dict[str, Any],
    ) -> str:
        """Generate a deterministic system library prefix."""
        hash_input = json.dumps(
            {"model_type": model_type, "quantization": quantization, "config": config, "overrides": overrides},
            sort_keys=True,
        )
        hash_value = hashlib.md5(hash_input.encode()).hexdigest()[:12]
        prefix = f"{model_type}_{quantization}_{hash_value}".replace("-", "_")
        return prefix

    def _compute_cache_key(
        self,
        config: Dict[str, Any],
        overrides: Dict[str, Any],
        opt: str,
        device: str,
        model_type: str,
        quantization: str,
        system_lib_prefix: Optional[str],
    ) -> str:
        """Compute a deterministic cache key for the compilation."""
        key_data = {
            "model_config": config,
            "overrides": overrides,
            "opt": opt,
            "device": device,
            "model_type": model_type,
            "quantization": quantization,
            "system_lib_prefix": system_lib_prefix,
        }
        key_json = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_json.encode()).hexdigest()

    def _run_compile(
        self,
        model_path: Path,
        device: str,
        overrides: Dict[str, Any],
        opt: str,
        output_path: Path,
        system_lib_prefix: Optional[str],
    ) -> None:
        """Execute the mlc_llm compile command."""
        overrides_str = ";".join(f"{k}={v}" for k, v in overrides.items()) if overrides else ""

        cmd = [
            sys.executable,
            "-m",
            "mlc_llm",
            "compile",
            str(model_path),
            "--opt",
            opt,
            "--device",
            device,
            "--output",
            str(output_path),
        ]

        if overrides_str:
            cmd.extend(["--overrides", overrides_str])

        if system_lib_prefix:
            cmd.extend(["--system-lib-prefix", system_lib_prefix + "_"])

        logger.info("Running compilation: %s", " ".join(cmd))

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            raise RuntimeError(
                f"Compilation failed (exit code {result.returncode}):\n{result.stderr}"
            )

        if not output_path.is_file():
            raise RuntimeError(f"Compilation produced no output at: {output_path}")

        logger.info("Compilation successful: %s", output_path)
