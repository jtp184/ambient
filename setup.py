"""Keep deleted modules and QML out of wheels built in an older checkout."""

from tempfile import TemporaryDirectory

from setuptools import setup

# Setuptools copies the entire build tree into a wheel, including files from
# earlier releases. Give each build a fresh tree without deleting user files.
with TemporaryDirectory(prefix="ambient-build-") as build:
    setup(options={"build": {"build_base": build}})
