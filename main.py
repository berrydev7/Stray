#!/usr/bin/env python3
"""Convert explicitly selected UI literals to UTF-16 Smali arrays."""
import argparse
import zipfile
import tempfile
import stat
import os
import json
import re
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

PATTERN = re.compile(r'^(\s*)const-string(?:/jumbo)?\s+([vp]\d+),\s+("(?:\\.|[^"\\])*")\s*(?:#.*)?$')
# Access flags are optional. Restrict whitespace to a single declaration line.
CLASS = re.compile(
    r'^[ \t]*\.class[ \t]+(?P<flags>(?:[^ \t\r\n;#]+[ \t]+)*)'
    r'(?P<descriptor>L[^;\s]+;)[ \t]*(?:#[^\r\n]*)?\r?$', re.M
)
INSTRUCTION = re.compile(r'^\s*const-string(?:/jumbo)?\s')


def class_skip_reason(cls):
    if cls is None:
        return 'Missing or unsupported class declaration'
    if 'interface' in cls['flags'].split():
        return 'Interface class is not supported by this converter'
    return None


def literal_counts(source, selected):
    """Read-only inventory of exact selected instruction literals."""
    counts = Counter()
    for line in source.splitlines():
        match = PATTERN.fullmatch(line)
        if not match:
            continue
        try:
            value = json.loads(match[3])
        except ValueError:
            continue
        if value in selected:
            counts[value] += 1
    return counts


def report_excluded_class(source, reason, report):
    """Account for instructions even when their class cannot be rewritten."""
    for lineno, line in enumerate(source.splitlines(), 1):
        if not INSTRUCTION.match(line):
            continue
        match = PATTERN.fullmatch(line)
        if match is None:
            report('FAILED', lineno, line.strip(), 'Unsupported instruction format')
            continue
        try:
            value = json.loads(match[3])
        except ValueError:
            report('FAILED', lineno, match[3], 'Invalid literal escape')
            continue
        report('SKIPPED', lineno, value, reason)


def units(value):
    data = value.encode('utf-16-le', errors='surrogatepass')
    return [int.from_bytes(data[i:i+2], 'little') for i in range(0, len(data), 2)]

def helper(name, value):
    data = units(value)
    lines = [f'.method private static {name}()Ljava/lang/String;', '    .registers 2', f'    const v0, {len(data)}', '    new-array v0, v0, [C']
    if data:
        lines.append('    fill-array-data v0, :data')
    lines += ['    new-instance v1, Ljava/lang/String;', '    invoke-direct {v1, v0}, Ljava/lang/String;-><init>([C)V', '    invoke-virtual {v1}, Ljava/lang/String;->intern()Ljava/lang/String;', '    move-result-object v1', '    return-object v1']
    if data:
        lines += ['    :data', '    .array-data 2'] + [f'        0x{x:04x}s' if x < 32768 else f'        -0x{65536-x:04x}s' for x in data] + ['    .end array-data']
    return '\n'.join(lines + ['.end method', ''])

def convert(source, selected, report=None):
    report = report or (lambda *args: None)
    cls = CLASS.search(source)
    reason = class_skip_reason(cls)
    if reason:
        report_excluded_class(source, reason, report)
        return source, 0
    names = {}; methods = []; output = []; count = 0; inside = False
    for lineno, line in enumerate(source.splitlines(keepends=True), 1):
        stripped = line.strip()
        if stripped.startswith('.method '): inside = True
        if stripped == '.end method': inside = False
        match = PATTERN.fullmatch(line.rstrip('\r\n')) if inside else None
        if match:
            try: value = json.loads(match[3])
            except ValueError: value = None
            if value in selected:
                reused = value in names
                if value not in names:
                    n = len(names)
                    name = f'bmaStrayArray{n}'
                    while name in source or name in names.values():
                        n += 1; name = f'bmaStrayArray{n}'
                    names[value] = name; methods.append(helper(name, value))
                indent, reg = match[1], match[2]
                output.append(f"{indent}invoke-static {{}}, {cls['descriptor']}->{names[value]}()Ljava/lang/String;\n{indent}move-result-object {reg}\n")
                report("REUSED" if reused else "SUCCESS", lineno, value, "Existing array" if reused else "Converted to UTF-16 array")
                count += 1; continue
            report("FAILED" if value is None else "SKIPPED", lineno, match[3] if value is None else value, "Invalid literal escape" if value is None else "Not selected in configuration")
        elif inside and re.match(r"\s*const-string(?:/jumbo)?\s", line):
            report("FAILED", lineno, line.strip(), "Unsupported instruction format")
        output.append(line)
    return ''.join(output) + ('\n' + '\n'.join(methods) if methods else ''), count

from terminal_ui import Terminal
VERSION = "5.3.0"
ui = Terminal()

def stage(number, label): ui.stage(number, label)
def progress(i, total, count, start): ui.progress(i, total, count, start)

def convert_zip(src, dst, selected, report=None, *, audit=None):
    total = changed = 0
    before, after = Counter(), Counter()
    excluded = []
    start = time.monotonic()
    with zipfile.ZipFile(src) as zin:
        entries = zin.infolist()
        seen = set()
        for entry in entries:
            name = entry.filename
            if (name.startswith('/') or '\\' in name or '..' in name.split('/')
                    or name in seen or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError(f'Unsafe or duplicate ZIP entry: {name}')
            seen.add(name)
        files = sum(not e.is_dir() and e.filename.endswith('.smali') for e in entries)
        if not files:
            raise ValueError('ZIP contains no Smali files')
        with tempfile.TemporaryDirectory(dir=dst.parent) as temp:
            pending = Path(temp) / 'output.zip'
            stage(2, 'Processing UI literals')
            i = 0
            with zipfile.ZipFile(pending, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
                for entry in entries:
                    data = zin.read(entry)
                    if not entry.is_dir() and entry.filename.endswith('.smali'):
                        source = data.decode('utf-8')
                        reason = class_skip_reason(CLASS.search(source))
                        if reason:
                            excluded.append({'file': entry.filename, 'reason': reason})
                        before.update(literal_counts(source, selected))
                        new, n = convert(source, selected, lambda *args: report(entry.filename, *args) if report else None)
                        after.update(literal_counts(new, selected))
                        if n:
                            data = new.encode('utf-8')
                            changed += 1
                            total += n
                        i += 1
                        progress(i, files, total, start)
                    zout.writestr(entry, data)
            stage(3, 'Validating ZIP output')
            with zipfile.ZipFile(pending) as check:
                if check.testzip() is not None or check.namelist() != zin.namelist():
                    raise ValueError('ZIP integrity validation failed')
            if sum(before.values()) - sum(after.values()) != total:
                raise ValueError('Conversion coverage check failed: reported count differs from archive contents')
            with dst.open('xb') as target:
                try:
                    with pending.open('rb') as source:
                        shutil.copyfileobj(source, target)
                except BaseException:
                    target.close()
                    dst.unlink()
                    raise
    if audit is not None:
        audit.update(matched=sum(before.values()), remaining=sum(after.values()),
                     missing=sorted(set(selected) - before.keys()),
                     residual=dict(sorted(after.items())), excluded_classes=excluded)
    return files, changed, total, time.monotonic()-start


def output_path(src):
    dst = src.with_name(src.stem + '_Stray.zip')
    index = 2
    while dst.exists() or dst.is_symlink():
        dst = src.with_name(f'{src.stem}_Stray_{index}.zip')
        index += 1
    return dst


def discover_strings(src):
    found = set(); occurrences = invalid = files = 0
    with zipfile.ZipFile(src) as archive:
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.endswith('.smali'): continue
            files += 1
            with archive.open(entry) as stream:
                for raw in stream:
                    line = raw.decode('utf-8').rstrip('\r\n')
                    if not re.match(r"\s*const-string(?:/jumbo)?\s", line): continue
                    match = PATTERN.fullmatch(line)
                    if not match: invalid += 1; continue
                    try: value = json.loads(match[3])
                    except ValueError: invalid += 1; continue
                    found.add(value); occurrences += 1
    if not files: raise ValueError('ZIP contains no Smali files')
    return sorted(found), occurrences, invalid, files


def export_strings(src, values, suffix='_strings'):
    n = 1
    while True:
        dst = src.with_name(src.stem + suffix + (f'_{n}' if n > 1 else '') + '.json')
        try:
            with dst.open('x', encoding='utf-8') as f:
                json.dump(values, f, ensure_ascii=True, indent=2)
            return dst
        except FileExistsError: n += 1


def ui_candidates(values):
    # Conservative review list: natural-language phrases, not identifiers or URLs.
    return [v for v in values if len(v) <= 160 and re.fullmatch(r"[^\W\d_]+(?:[ ,.!?…:-]+[^\W\d_]+)+[.!?…]*", v, re.UNICODE)]


def interactive_menu(config, run):
    while True:
        ui.clear()
        ui.operation = "Workspace"
        ui.banner(VERSION)
        choice = ui.menu()
        if choice in ("1", "2", "3", "4", "5", "6"):
            ui.clear()
            ui.operation = {"1":"Convert ZIP", "2":"Inspect ZIP", "3":"Settings", "4":"Help and about", "5":"Extract strings", "6":"Find UI strings"}[choice]
            ui.banner(VERSION)
        if choice == '0':
            from rich.prompt import Confirm
            if Confirm.ask('Exit application?', default=False, console=ui.console):
                ui.clear(); ui.line('Session closed.', 'muted'); return None
            continue
        if choice == '1':
            raw = ui.prompt()
            candidate = Path(raw.strip().strip(chr(34)+chr(39))).expanduser()
            if raw and candidate.is_file() and candidate.suffix.lower() == '.zip':
                try: run(raw)
                except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc: ui.error(exc)
            else: ui.error('The ZIP file could not be found. Check its path and storage permissions.')
        elif choice == '2':
            try:
                raw = ui.prompt()
                candidate = Path(raw.strip().strip(chr(34)+chr(39))).expanduser()
                with zipfile.ZipFile(candidate) as archive:
                    bad = archive.testzip()
                    if bad is not None:
                        raise ValueError(f'CRC failure: {bad}')
                    entries = archive.infolist()
                    ui.details('ZIP INSPECTOR', [('Archive', candidate), ('Entries', len(entries)), ('Smali files', sum(not e.is_dir() and e.filename.endswith('.smali') for e in entries)), ('CRC', 'Valid')])
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
                ui.error(exc)
        elif choice == '3':
            try:
                selected = json.loads(config.read_text(encoding='utf-8'))
                if not isinstance(selected, list) or not all(isinstance(x, str) for x in selected):
                    raise ValueError('Expected a JSON list of strings')
                ui.details('SETTINGS', [('File', config), ('Unique literals', len(set(selected))), ('Engine', 'UTF-16')])
            except (OSError, ValueError) as exc:
                ui.error(exc)
        elif choice == '4':
            ui.details('HELP AND ABOUT', [('Version', VERSION), ('License', 'MIT'), ('Usage', 'python main.py or python main.py input.zip'), ('Storage', 'termux-setup-storage'), ('Output', 'Saved beside the source ZIP without replacing existing files')])
        elif choice in ('5', '6'):
            try:
                candidate = Path(ui.prompt().strip().strip(chr(34)+chr(39))).expanduser()
                values, occurrences, invalid, files = discover_strings(candidate)
                if choice == '6':
                    values = ui_candidates(values)
                    dst = export_strings(candidate, values, '_ui_candidates')
                    ui.line('Review candidate JSON before using --strings. No conversion performed.', 'warning')
                else:
                    dst = export_strings(candidate, values)
                ui.details('EXPORT COMPLETE' if values else 'NO STRINGS FOUND', [('Smali files', files), ('Detected occurrences', occurrences), ('Unique exported', len(values)), ('Unsupported', invalid), ('Output', dst)])
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc: ui.error(exc)
        else:
            ui.line('That menu option does not exist. Enter a number from 0 to 6.', 'warning')
        ui.pause()


def main():
    global ui
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', nargs='?', help='Source ZIP path (prompted if omitted)')
    p.add_argument('--strings', type=Path, default=Path(__file__).resolve().with_name('strings.json'), help='JSON list of exact UI literals')
    p.add_argument('--version', action='version', version=VERSION)
    p.add_argument('--no-color', action='store_true')
    p.add_argument('--no-animation', action='store_true')
    p.add_argument('--quiet', action='store_true')
    p.add_argument('--debug', action='store_true')
    p.add_argument('--json', action='store_true', help='Machine-readable result on stdout')
    a = p.parse_args()
    ui = Terminal(no_color=a.no_color, no_animation=a.no_animation, quiet=a.quiet)
    def run(raw):
        ui.events.clear(); ui.fields.clear(); ui.counts.clear(); ui.current=""; ui.metrics=(0,0,0,0.,0.,0.); ui.eta=None; ui.last=0
        if a.input is not None: ui.banner(VERSION)
        src = Path(raw.strip().strip('\"\'')).expanduser().absolute()
        if not src.is_file() or src.suffix.lower() != '.zip':
            raise ValueError('Use an existing input ZIP.')
        dst = output_path(src)
        selected = json.loads(a.strings.read_text(encoding='utf-8'))
        if not isinstance(selected, list) or not all(isinstance(x, str) for x in selected):
            raise ValueError('Expected a JSON list of strings')
        ui.field('INPUT', src); ui.field('OUTPUT', dst); ui.field('CONFIG', a.strings.resolve()); ui.field('LITERALS', f'{len(set(selected))} selected')
        ui.rule(); stage(1, 'Preparing ZIP workspace')
        dst.parent.mkdir(parents=True, exist_ok=True)
        log = dst.with_suffix('.log')
        counts = dict.fromkeys(('SUCCESS','REUSED','SKIPPED','FAILED'), 0)
        audit = {}
        with log.open('x', encoding='utf-8') as report_file:
            def record(path, status, line, value, reason):
                counts[status] += 1
                event = dict(status=status, file=path, line=line, string=value, reason=reason)
                report_file.write(json.dumps(event, ensure_ascii=True) + '\n')
                ui.conversion_event(event)
            result = convert_zip(src, dst, set(selected), record, audit=audit)
        ui.clear(); ui.banner(VERSION)
        ui.details('Conversion report', [(k, v) for k,v in counts.items()] + [('Report', log)])
        if not result[2]: ui.line('No strings were converted. Review the selected strings in your JSON configuration.', 'warning')
        ui.details('Coverage audit', [('Configuration', a.strings.resolve()),
            ('Matched before', audit['matched']), ('Remaining after', audit['remaining']),
            ('Not found in source', len(audit['missing'])), ('Excluded classes', len(audit['excluded_classes']))])
        if audit['remaining']:
            ui.line('Some selected instructions remain. Review the report for the reason.', 'warning')
        ui.summary(*result, remaining=audit['remaining'])
        ui.field('INPUT BYTES', src.stat().st_size)
        ui.field('OUTPUT BYTES', dst.stat().st_size)
        ui.field('SAVED TO', dst)
        if a.json:
            print(json.dumps(dict(zip(('files','changed','literals','elapsed'),result), output=str(dst), audit=audit), ensure_ascii=True))
    try:
        if a.input is None:
            if not sys.stdin.isatty(): raise ValueError('Provide ZIP path in non-interactive mode.')
            interactive_menu(a.strings, run)
        else: run(a.input)
    except (KeyboardInterrupt, EOFError):
        ui.finish()
        p.exit(130, "\nCancelled.\n")
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        ui.finish()
        if a.debug: raise
        ui.error(exc)
        p.exit(1, f'\nProcessing failed: {exc}\n')

if __name__ == '__main__': main()
