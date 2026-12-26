# spaceshot

[![PyPI version](https://img.shields.io/pypi/v/spaceshot)](https://pypi.org/project/spaceshot/)
[![Python](https://img.shields.io/pypi/pyversions/spaceshot)](https://pypi.org/project/spaceshot/)
[![Downloads](https://img.shields.io/pypi/dm/spaceshot)](https://pypi.org/project/spaceshot/)
[![License](https://img.shields.io/github/license/gt-space/spaceshot)](https://github.com/gt-space/spaceshot/blob/main/LICENSE.md)
[![Build](https://github.com/gt-space/spaceshot/actions/workflows/check.yml/badge.svg)](https://github.com/gt-space/spaceshot/actions)

spaceshot is a Python-native 6DOF flight simulator for rockets, solved together with its fluid systems in [FullFlow](https://github.com/saakethramoju/FullFlow).

## Installation

spaceshot works with Python 3.11 through 3.14 on Windows, Linux and macOS.

```sh
pip3 install spaceshot
```

Reading a STEP file also needs the CAD extra, and Python 3.12 or newer:

```sh
pip3 install "spaceshot[cad]"
```
