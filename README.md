# FullDOF

[![PyPI version](https://img.shields.io/pypi/v/fulldof)](https://pypi.org/project/fulldof/)
[![Python](https://img.shields.io/pypi/pyversions/fulldof)](https://pypi.org/project/fulldof/)
[![Downloads](https://img.shields.io/pypi/dm/fulldof)](https://pypi.org/project/fulldof/)
[![License](https://img.shields.io/github/license/gt-space/FullDOF)](https://github.com/gt-space/FullDOF/blob/main/LICENSE.md)
[![Build](https://github.com/gt-space/FullDOF/actions/workflows/check.yml/badge.svg)](https://github.com/gt-space/FullDOF/actions)

FullDOF is a Python-native 6DOF flight simulator for any vehicle, solved together with its fluid systems in [FullFlow](https://github.com/saakethramoju/FullFlow).

## Installation

FullDOF works with Python 3.11 through 3.14 on Windows, Linux and macOS.

```sh
pip3 install fulldof
```

Reading a STEP file also needs the CAD extra, and Python 3.12 or newer:

```sh
pip3 install "fulldof[cad]"
```
