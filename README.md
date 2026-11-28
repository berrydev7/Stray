# BMA-Stray Converter

**Berry Mod Apk · String To Array** | v5.3.0 | MIT

A ZIP-to-ZIP Smali converter for explicitly selected UI literals, with a Rich terminal dashboard designed for mobile terminals. The converter preserves archive entry names and non-Smali contents, and writes UTF-16 character arrays for selected method literals.

## Installation (Termux)

```sh
pkg install python
termux-setup-storage
python -m pip install -r requirements.txt
python main.py
```

Choose 1 (Convert ZIP) in the main menu, then enter a ZIP path. The interactive terminal clears on startup and when changing screens. Options 1–6 return to the menu after Enter; 0 exits after confirmation. A positional ZIP argument still bypasses the menu. For example `/sdcard/Download/Dialog.zip` produces `/sdcard/Download/Dialog_Stray.zip`. Existing outputs receive a numbered suffix. Source files are not overwritten.

## Configuration

Edit `strings.json` as a JSON list of exact UI strings, e.g. `["Hello", "Welcome"]`. Unselected literals remain unchanged. No XOR encryption is used.

## Automation

```sh
python main.py /sdcard/Download/Dialog.zip --strings strings.json --json
```

| Option | Purpose |
|---|---|
| `--strings PATH` | Exact literal selection |
| `--no-color` | Disable color |
| `--no-animation` | Disable live rendering |
| `--quiet` | Suppress dashboard |
| `--json` | Result on stdout; diagnostics on stderr |
| `--debug` | Show exception traceback |
| `--version` | Print version |
| `--help` | Show help |

## Validation and limitations

ZIP entry names and CRC are checked before publishing. Unsafe paths and duplicate entries are rejected. This is not an APK assembler or runtime verifier. Assemble and test the result on Android. The converter does not remove metadata strings or all const-string instructions. Interfaces are skipped. Only exact selected literals are transformed.

## Troubleshooting

- Storage permission errors: run `termux-setup-storage` and grant access.
- Missing Rich: install `requirements.txt`.
- No conversions: verify the exact strings in your configuration.
- Invalid ZIP: supply an archive containing Smali files.

## Development

```sh
python -m unittest discover -s tests -v
```

See `LICENSE` and `CONTRIBUTING.md`.

### Interactive menu
Run `python main.py` to choose Convert ZIP, Inspect ZIP (CRC), Settings, Help and about, Extract strings, Find UI strings, or Exit (0). Positional ZIP arguments bypass the menu.

### Conversion log
Each matched instruction reports SUCCESS, REUSED, SKIPPED or FAILED. The sibling `_Stray.log` contains JSON Lines with the original literal, source path, line and reason. Logs may contain sensitive text; review before sharing. Only explicitly selected literals are converted. Zero conversions produce a warning.

## Navigation update
Menu 5 exports independently discovered literals beside the input ZIP. Full conversion logs remain in the .log file. Interactive conversion returns to the menu after Enter.

### String discovery (5.0.0)
Menu 5 exports unique decoded const-string and const-string/jumbo literals independently of strings.json. Menu 6 exports a conservative natural-language candidate list for manual review; it does not convert automatically. Unsupported literal formats are counted. Existing JSON files are never overwritten. Use reviewed UI literals with `python main.py input.zip --strings reviewed.json`.

## Flagship UI

Run `python main.py` for the control center. Use `--no-animation` for static progress, `--no-color` for monochrome, or `ASCII_ONLY=1` for plain branding and progress.

## Industrial spacing (5.1.0)

The terminal now uses inset surfaces, centered maximum-width content, spaced branding and a unified background per menu row. On taller terminals the rows gain vertical padding; on smaller terminals descriptions shorten without removing actions.  The processing and extraction algorithms are unchanged.

## Interface copy (5.2.0)

Menu titles, guidance, status labels, workspace and result messages use natural English without decorative punctuation. Technical file paths, CLI arguments and archive contents remain unchanged.

## Class parser and coverage audit (5.3.0)

Classes with no access modifier are now recognized, as are classes with modifiers. Interface classes remain excluded and their instruction-level logs give an explicit reason. The conversion screen shows the resolved configuration path, matching occurrences before conversion, remaining matching occurrences, missing configured values and excluded class counts. Use `--json` to see the full audit, including the missing values and residual counts. The archive is not published if the measured reduction disagrees with the conversion counter. This is an instruction-level text audit, not an assembler or runtime validation.

The included terminal preview captures are retained from v5.2.0; the UI theme is unchanged.
