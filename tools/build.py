"""Reproducible local wheel/sdist with the versions pinned in pyproject.toml.

Run from repository root after installing build requirements. SOURCE_DATE_EPOCH
fixes archive timestamps for wheel reproducibility, not Git commit dates.
"""
import os
from pathlib import Path
import setuptools.build_meta as backend

os.environ.setdefault('SOURCE_DATE_EPOCH', '1794787200')
Path('dist').mkdir(exist_ok=True)
print(backend.build_wheel('dist'))
print(backend.build_sdist('dist'))
