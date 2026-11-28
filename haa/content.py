"""Read the editable copy in content/home_copy.yaml.

The file uses a small, fixed subset of YAML so the app needs no extra package:
- nested mappings with two-space indentation ("key:" followed by indented lines),
- "key: value" pairs where the value is a double-quoted string, a number or a
  [list] of numbers,
- lists of strings ('- "text"') and lists of mappings ('- key: value' with the
  other keys of the item indented two more spaces),
- full-line comments starting with "#".
Anything else raises a ValueError with the line number, so a typo is easy to find.
"""

import json
from functools import lru_cache
from pathlib import Path

COPY_FILE = Path(__file__).resolve().parent.parent / "content" / "home_copy.yaml"


def _scalar(text, line_no):
    """A value: "string", number or [1, 2]."""
    text = text.strip()
    if text.startswith('"') or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"home_copy.yaml line {line_no}: cannot read value {text!r} ({error})") from None
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"home_copy.yaml line {line_no}: put text values in double quotes") from None


def _parse_block(lines, start, indent):
    """Parse the lines at exactly `indent` spaces from `start`; returns (value, next index)."""
    first_no, first = lines[start]
    if first.strip().startswith("- "):
        items = []
        i = start
        while i < len(lines):
            line_no, line = lines[i]
            level = len(line) - len(line.lstrip(" "))
            if level < indent:
                break
            if level != indent or not line.strip().startswith("- "):
                raise ValueError(f"home_copy.yaml line {line_no}: unexpected indentation")
            body = line.strip()[2:]
            if ":" in body and not body.startswith('"'):
                # a mapping item: this line holds its first key, the rest follow indented by two
                key, value = body.split(":", 1)
                item = {key.strip(): _scalar(value, line_no)}
                i += 1
                if i < len(lines) and len(lines[i][1]) - len(lines[i][1].lstrip(" ")) == indent + 2:
                    rest, i = _parse_block(lines, i, indent + 2)
                    item.update(rest)
                items.append(item)
            else:
                items.append(_scalar(body, line_no))
                i += 1
        return items, i

    mapping = {}
    i = start
    while i < len(lines):
        line_no, line = lines[i]
        level = len(line) - len(line.lstrip(" "))
        if level < indent:
            break
        if level != indent or ":" not in line:
            raise ValueError(f"home_copy.yaml line {line_no}: unexpected line {line.strip()!r}")
        key, value = line.strip().split(":", 1)
        if value.strip():
            mapping[key.strip()] = _scalar(value, line_no)
            i += 1
        else:
            if i + 1 >= len(lines):
                raise ValueError(f"home_copy.yaml line {line_no}: '{key}:' has no content")
            child_indent = len(lines[i + 1][1]) - len(lines[i + 1][1].lstrip(" "))
            if child_indent <= indent:
                raise ValueError(f"home_copy.yaml line {line_no}: '{key}:' has no indented content")
            mapping[key.strip()], i = _parse_block(lines, i + 1, child_indent)
    return mapping, i


def parse_copy(text):
    """Parse the text of a copy file into nested dicts and lists."""
    lines = [(n, raw.rstrip()) for n, raw in enumerate(text.splitlines(), start=1)
             if raw.strip() and not raw.strip().startswith("#")]
    value, end = _parse_block(lines, 0, 0)
    if end != len(lines):
        raise ValueError(f"home_copy.yaml line {lines[end][0]}: unexpected indentation")
    return value


@lru_cache(maxsize=4)
def _load(path, modified):
    return parse_copy(Path(path).read_text(encoding="utf-8"))


def load_copy(path=COPY_FILE):
    """The copy as nested dicts (re-read when the file changes)."""
    path = Path(path)
    return _load(str(path), path.stat().st_mtime)
