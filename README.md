# MLC-LLM Mobile Deployment

> Package and deploy large language models for on-device inference on iOS and Android using MLC-LLM.

## Overview

### What is this?

This workflow automates the process of taking a compiled MLC-LLM model and deploying it as a native mobile application. It handles model library compilation, weight bundling, native SDK building, and device deployment -- producing a fully functional on-device LLM chat app for iOS (Metal GPU) or Android (OpenCL GPU).

### Why use this?

Deploying LLMs on mobile devices requires coordinating multiple build systems (CMake, Xcode, Android NDK, Rust), managing model artifacts across platforms, and correctly configuring JIT compilation for mobile GPU targets. This workflow encapsulates that complexity into a single pipeline with configuration validation, environment checking, and automated packaging.

### When to use this?

Use this workflow when you need to:

- Run LLM inference entirely on-device without a server
- Build privacy-preserving AI applications where data never leaves the device
- Create offline-capable chatbots for mobile platforms
- Deploy quantized models (q4f16, q0f16, etc.) optimized for mobile GPU memory

**Example use cases:**
- Shipping an iOS app with an embedded 3B-parameter chat model
- Deploying multiple selectable models in an Android application
- Prototyping on-device LLM features with bundled or downloadable weights

---

## Quick Start

### Prerequisites

- Python 3.10+
- [MLC-LLM](https://github.com/mlc-ai/mlc-llm) source tree cloned locally
- **For iOS:** macOS with Xcode 14+, CMake, Rust
- **For Android:** Android NDK (v27 recommended), CMake, Rust, JDK 17+

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-mlc-ai-mlc-llm-mobile-deployment.git
cd workflow-mlc-ai-mlc-llm-mobile-deployment
pip install -r requirements.txt
```

### Basic Usage

**1. Check your build environment:**

```bash
python scripts/check_environment.py --platform ios
# or
python scripts/check_environment.py --platform android
```

**2. Validate your model configuration:**

```bash
python scripts/validate_config.py config/examples/ios_single_model.json
```

**3. Package models for mobile:**

```bash
python scripts/package.py \
    --config config/examples/ios_single_model.json \
    --mlc-llm-source-dir /path/to/mlc-llm \
    --output dist
```

**4. (Android only) Deploy weights to device:**

```bash
python scripts/deploy_android.py \
    --apk path/to/app-release.apk \
    --weights dist/
```

---

## Project Structure

```
workflow-mlc-ai-mlc-llm-mobile-deployment/
├── README.md
├── requirements.txt
├── setup.py
├── config/
│   ├── default.yaml                     # Default pipeline settings
│   └── examples/                        # Ready-to-use config examples
│       ├── ios_single_model.json        #   Single model for iOS
│       ├── ios_multi_model.json         #   Multiple models for iOS
│       └── android_multi_model.json     #   Multiple models for Android
├── src/
│   ├── packaging/                       # Model packaging orchestration
│   │   ├── config_parser.py             #   Config validation and parsing
│   │   └── packager.py                  #   Core packaging pipeline
│   ├── compilation/                     # JIT compilation for mobile
│   │   └── jit_compiler.py              #   Model library compilation
│   ├── deployment/                      # Platform-specific builders
│   │   ├── environment.py               #   Build environment verification
│   │   ├── ios_builder.py               #   iOS static library builder
│   │   └── android_builder.py           #   Android JNI builder + ADB deploy
│   └── utils/                           # Shared utilities
│       └── model_downloader.py          #   HuggingFace model downloading
├── scripts/                             # CLI entry points
│   ├── package.py                       #   Main packaging script
│   ├── check_environment.py             #   Environment verification
│   ├── validate_config.py               #   Config validation
│   └── deploy_android.py               #   Android device deployment
├── templates/                           # Config templates to copy and edit
│   ├── ios/mlc-package-config.json
│   └── android/mlc-package-config.json
├── tests/
│   └── test_config_parser.py
└── .gitignore
```

**Why this structure?** Mobile deployment is a multi-stage pipeline spanning configuration, compilation, and platform-specific builds. The `src/` directory separates these concerns: `packaging/` handles the orchestration logic, `compilation/` manages JIT model compilation, and `deployment/` contains platform-specific code for iOS and Android. The `scripts/` directory provides clear entry points for each stage, and `config/examples/` gives users working configurations they can copy and modify.

---

## Configuration

The core configuration is `mlc-package-config.json`, which specifies the target platform and models to deploy. See `templates/` for starting points.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `device` | Target platform: `"iphone"` or `"android"` | Required |
| `model_list[].model` | HuggingFace URL (`HF://mlc-ai/...`) or local path | Required |
| `model_list[].model_id` | Unique identifier for the model in the app | Required |
| `model_list[].estimated_vram_bytes` | Estimated GPU memory usage in bytes | Required |
| `model_list[].bundle_weight` | Embed weights in app binary | `false` |
| `model_list[].overrides.context_window_size` | Max context length (reduce for memory) | Model default |
| `model_list[].overrides.prefill_chunk_size` | Prefill batch size for mobile | `128` |

### Environment Variables

| Variable | Description |
|----------|-------------|
| `MLC_LLM_SOURCE_DIR` | Path to MLC-LLM source (alternative to `--mlc-llm-source-dir`) |
| `MLC_JIT_POLICY` | JIT cache policy: `ON`, `OFF`, `READONLY`, `REDO` |
| `MLC_LLM_HOME` | Cache directory for compiled models (default: `~/.cache/mlc_llm`) |
| `ANDROID_NDK` | Path to Android NDK (required for Android builds) |

---

## Detailed Usage

### Step-by-Step Guide

#### Step 1: Set up build environment

Install platform-specific dependencies:

**iOS (macOS only):**
```bash
# Install Xcode from Mac App Store, then:
xcode-select --install
brew install cmake
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
rustup target add aarch64-apple-ios
brew install git-lfs && git lfs install
```

**Android:**
```bash
# Install Android Studio with NDK (v27.0.11718014 recommended)
# Set environment variables:
export ANDROID_NDK=$HOME/Android/Sdk/ndk/27.0.11718014
export TVM_NDK_CC=$ANDROID_NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang

# Install Rust Android target:
rustup target add aarch64-linux-android
```

#### Step 2: Configure model packaging

Copy a template and customize it:

```bash
cp templates/ios/mlc-package-config.json my-config.json
# Edit my-config.json with your model selection
```

For memory-constrained devices, reduce `context_window_size` and `prefill_chunk_size`:

```json
{
  "overrides": {
    "context_window_size": 1024,
    "prefill_chunk_size": 64
  }
}
```

#### Step 3: Package model libraries

```bash
python scripts/package.py \
    --config my-config.json \
    --mlc-llm-source-dir /path/to/mlc-llm \
    --output dist
```

This downloads models, JIT-compiles for the target GPU, bundles weights (if configured), and builds platform-specific native libraries. Output structure:

```
dist/
├── bundle/
│   ├── mlc-app-config.json        # Runtime model registry
│   └── {model_id}/                # Bundled weights (if bundle_weight=true)
└── lib/
    ├── libmodel_iphone.a          # iOS static library
    └── mlc4j/                     # Android Gradle module (JNI bindings)
```

#### Step 4: Build the native app

**iOS:** Open `ios/MLCChat/MLCChat.xcodeproj` in Xcode. Select a physical device target and build (Cmd+R). The project links libraries from `dist/lib/` automatically.

**Android:** Open `android/MLCChat/` in Android Studio. Connect a device with USB debugging enabled and run the build.

#### Step 5: Deploy and test

**iOS:** Xcode handles deployment directly to the connected device.

**Android (non-bundled weights):**
```bash
python scripts/deploy_android.py \
    --apk android/MLCChat/app/release/app-release.apk \
    --weights dist/
```

### Advanced Options

**Force recompilation** (bypass JIT cache):
```bash
MLC_JIT_POLICY=REDO python scripts/package.py --config my-config.json --mlc-llm-source-dir /path/to/mlc-llm
```

**Build for iOS simulator** (Apple Silicon Mac):
The iOS build script supports `--simulator` and `--arch` flags for simulator builds, though GPU inference is only available on physical devices.

**Multiple models:** Add additional entries to `model_list` in the config. The app will present a model selector UI at runtime.

---

## Development

### Running Tests

```bash
pip install pytest
PYTHONPATH=src pytest tests/ -v
```

### Code Style

The project uses standard Python conventions with type hints on all function signatures.

```bash
pip install ruff
ruff check src/ scripts/
```

---

## References

- [MLC-LLM GitHub Repository](https://github.com/mlc-ai/mlc-llm)
- [MLC-LLM Documentation](https://llm.mlc.ai/docs)
- [iOS Deployment Guide](https://llm.mlc.ai/docs/deploy/ios.html)
- [Android Deployment Guide](https://llm.mlc.ai/docs/deploy/android.html)
- [Model Packaging Guide](https://llm.mlc.ai/docs/compilation/package_libraries_and_weights.html)

---

## License

This workflow is provided under the Apache 2.0 License, consistent with MLC-LLM.
