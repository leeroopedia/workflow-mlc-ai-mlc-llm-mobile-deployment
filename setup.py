"""Setup script for MLC-LLM Mobile Deployment workflow."""

from setuptools import setup, find_packages

setup(
    name="mlc-llm-mobile-deployment",
    version="0.1.0",
    description="Workflow for packaging and deploying MLC-LLM models on iOS and Android",
    author="MLC-LLM Community",
    python_requires=">=3.10",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "pyyaml>=6.0",
        "jsonschema>=4.17",
        "requests>=2.28",
        "tqdm>=4.65",
    ],
    entry_points={
        "console_scripts": [
            "mlc-mobile-deploy=packaging.packager:main",
        ],
    },
)
