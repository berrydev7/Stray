<div align="center">

<img src="assets/banner.svg" alt="Stray — Smali string to array toolkit" width="100%">

<br>

[![Release](https://img.shields.io/badge/Release-5.3.0-FFB800?style=flat-square)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3-292929?style=flat-square&logo=python&logoColor=white)](requirements.txt)
[![License](https://img.shields.io/badge/License-MIT-B5E853?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Termux%20%26%20Linux-292929?style=flat-square)](#getting-started)

**Transform strings. Preserve functionality.**

[Getting started](#getting-started) · [Features](#features) · [Usage](#usage) · [Documentation](#command-line-reference)

</div>

## Overview

**Stray** is a Python toolkit for extracting Smali string literals and converting explicitly selected UI text into UTF-16 character arrays. It works directly with ZIP archives and provides a responsive terminal interface built with Rich.

No manual archive extraction is required. Original archive entry names and non-Smali contents are preserved.

## Terminal experience

<div align="center">
<img src="assets/terminal.png" width="440" alt="Actual Stray terminal menu captured at 40 columns">
<br><sub>Actual terminal capture from v5.1.0, showing the Industrial Amber interface. Menu wording has since been refined.</sub>
</div>

## Features

| Capability | Description |
| :--- | :--- |
| ZIP conversion | Convert selected UI literals directly from a Smali archive. |
| String discovery | Export unique decoded method literals to JSON. |
| UI candidates | Discover natural-language candidates for manual review. |
| Coverage audit | Compare selected literal occurrences before and after conversion. |
| Archive inspection | Check ZIP structure and CRC integrity. |
| Detailed reports | Record conversion status, source location and reason. |
| Responsive interface | Amber and graphite surfaces, adaptive layouts and live progress. |
| Automation | Machine-readable JSON output and optional static rendering. |

## Getting started

### Termux

```bash
pkg install python git
termux-setup-storage
git clone https://github.com/berrydev7/Stray.git
cd Stray
python -m pip install -r requirements.txt
python main.py
```

### Linux

```bash
git clone https://github.com/berrydev7/Stray.git
cd Stray
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## Usage

| Menu | Operation |
| :---: | :--- |
| 1 | Convert ZIP |
| 2 | Inspect ZIP |
| 3 | Settings |
| 4 | Help and about |
| 5 | Extract strings |
| 6 | Find UI strings |
| 0 | Exit |

Provide a ZIP containing Smali classes when prompted. Output files are saved beside the source archive. Existing outputs receive numbered suffixes rather than being overwritten.

```text
Download/
├── Dialog.zip
├── Dialog_Stray.zip
├── Dialog_Stray.log
└── Dialog_strings.json
```

The JSON file is generated separately by the extraction operation.

### Configuration

`strings.json` contains an exact list of UI literals selected for conversion. Unselected literals remain unchanged. Menu 5 extracts independently of this configuration; menu 6 produces candidates for review, not automatic conversion.

## Command-line reference

```bash
python main.py --help
python main.py --version
```

| Argument | Description |
| :--- | :--- |
| `--strings PATH` | Select a JSON configuration file |
| `--json` | Machine-readable result on stdout |
| `--quiet` | Suppress dashboard |
| `--no-color` | Disable terminal colors |
| `--no-animation` | Disable live rendering |
| `--debug` | Show exception traceback |
| `--version` | Print current version |
| `--help` | Show command help |

## Conversion reports

| Status | Meaning |
| :--- | :--- |
| SUCCESS | Literal converted |
| REUSED | Existing array helper reused |
| SKIPPED | Literal excluded or not selected |
| FAILED | Conversion could not be performed |

Reports use JSON Lines and may contain original literal values. Review them before sharing.

## Validation and scope

> [!IMPORTANT]
> ZIP validation and literal coverage checks do not establish Android runtime compatibility. Assemble and test the resulting Smali on Android before distribution.

Stray uses UTF-16 arrays without XOR encryption. Interface classes are excluded. Field values, annotations and metadata are not universally transformed. Version 5.3.0 fixes class declarations without access modifiers and adds instruction-level coverage auditing.

## Troubleshooting

| Problem | Resolution |
| :--- | :--- |
| Storage access denied | Run `termux-setup-storage` and grant access. |
| Rich is missing | Install `requirements.txt`. |
| No strings changed | Check the active configuration and exact literal values. |
| Invalid archive | Supply a valid ZIP containing Smali files. |
| Display issues | Try `--no-color` or `--no-animation`. |

## Development

```bash
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidance and [CHANGELOG.md](CHANGELOG.md) for release history.

## License

Released under the [MIT License](LICENSE).

<div align="center">
<br>
<strong>STRAY</strong><br>
<sub>Developed by Berry Mod Apk</sub>
</div>
