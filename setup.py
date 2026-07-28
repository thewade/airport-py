#!/usr/bin/env python
# This file must remain executable by Python 2.6.

from __future__ import absolute_import

from setuptools import find_packages, setup


setup(
    name="airport-cli-replica",
    version="0.1.0.dev2",
    description=(
        "Clean-room CoreWLAN reimplementation of the historical macOS "
        "airport scan CLI"
    ),
    long_description=open("README.md").read(),
    package_dir={"": "src"},
    packages=find_packages("src"),
    entry_points={
        "console_scripts": [
            "airport-repl=airport_repl.cli:main",
            "airport-scan=airport_repl.cli:main",
        ],
    },
    install_requires=[
        "pyobjc-framework-CoreWLAN; sys_platform == 'darwin'",
    ],
    python_requires=">=2.6",
    classifiers=[
        "Development Status :: 2 - Pre-Alpha",
        "Environment :: Console",
        "Operating System :: MacOS :: MacOS X",
        "Programming Language :: Python :: 2",
        "Programming Language :: Python :: 2.6",
        "Programming Language :: Python :: 2.7",
        "Programming Language :: Python :: 3",
        "Topic :: System :: Networking",
    ],
)
