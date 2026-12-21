from pathlib import Path

from setuptools import find_packages, setup

import re

HERE = Path(__file__).resolve().parent


def get_version():
    init = (HERE / "aipipe" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', init, re.MULTILINE)
    if not match:
        raise RuntimeError("Unable to find __version__ in aipipe/__init__.py")
    return match.group(1)


setup(
    name="aipipe",
    version=get_version(),
    packages=find_packages(exclude=["tests", "tests.*"]),
    install_requires=[
        "openai>=1.0.0",
        "click>=8.0.0",
        "python-dotenv>=0.19.0",
    ],
    extras_require={
        "dev": ["pytest>=7.0"],
    },
    entry_points={
        "console_scripts": [
            "aipipe=aipipe.cli:main",
        ],
    },
    author="x-zx",
    author_email="5622430+x-zx@users.noreply.github.com",
    description="AI pipeline command line tool for processing data with prompts",
    long_description=(HERE / "README.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    url="https://github.com/x-zx/aipipe",
    license="MIT",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
) 