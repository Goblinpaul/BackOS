"""Catalogue fragments for the native PC UI (win_app/nativo) in languages this branch has no .po for.

Front 05 owns locales/<code>.po for de/es/fr/ja/ko/ru/zh; creating them here would collide at
integration. Instead this front keeps, per language, a fragment with only the native strings
(locales/frente02-nativo/<code>.po), and integration merges it into front 05's catalogue:

  py -3 tools/nativo_po_fragment.py make  <code> <target.po|-> <fragment.po>   # missing native entries, msgstr empty
  py -3 tools/nativo_po_fragment.py merge <fragment.po> <target.po>            # fill empty / append absent, in place
  py -3 tools/nativo_po_fragment.py fill  <fragment.po> <source.po>            # empty entries <- source translations
  py -3 tools/nativo_po_fragment.py check <fragment.po>                      # rc 1 if any entry is untranslated

merge only touches entries whose msgstr is empty in the target (a translation already there wins)
and leaves every other block byte for byte as it was.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.i18n import parse_po  # noqa: E402

NATIVE = "win_app/nativo"


def key(entry: dict) -> tuple:
    return entry.get("msgctxt"), entry["msgid"]


def quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def serialize(entry: dict) -> str:
    lines = [c for c in entry["comments"]]
    if entry["flags"]:
        lines.append("#, " + ", ".join(sorted(entry["flags"])))
    if entry.get("msgctxt") is not None:
        lines.append("msgctxt " + quote(entry["msgctxt"]))
    lines.append("msgid " + quote(entry["msgid"]))
    strs = entry["msgstr"] or [""]
    if entry.get("msgid_plural") is not None:
        lines.append("msgid_plural " + quote(entry["msgid_plural"]))
        lines += [f"msgstr[{i}] " + quote(s) for i, s in enumerate(strs)]
    else:
        lines.append("msgstr " + quote(strs[0]))
    return "\n".join(lines)


def translated(entry: dict) -> bool:
    return bool(entry["msgstr"]) and all(entry["msgstr"])


def read(path: Path) -> list[dict]:
    return parse_po(path.read_text(encoding="utf-8")) if path.is_file() else []


def native_entries() -> list[dict]:
    return [e for e in read(ROOT / "locales" / "beamer.pot")
            if e["msgid"] and any(NATIVE in c for c in e["comments"])]


def make(code: str, target: str, out: str) -> int:
    have = {key(e): e for e in (read(Path(target)) if target != "-" else [])}
    pt = {key(e): e for e in read(ROOT / "locales" / "pt.po")}
    body = []
    for e in native_entries():
        if key(e) in have and translated(have[key(e)]):
            continue
        ref = pt.get(key(e))
        comments = [c for c in e["comments"] if c.startswith("#:")]
        if ref and translated(ref):
            comments.insert(0, "#. pt: " + " | ".join(ref["msgstr"]))
        body.append(serialize({**e, "comments": comments, "flags": set(e["flags"]),
                               "msgstr": [""] * (2 if e.get("msgid_plural") is not None else 1)}))
    header = (f'msgid ""\nmsgstr ""\n"Language: {code}\\n"\n"Content-Type: text/plain; charset=UTF-8\\n"\n'
              f'"X-Beamer-Status: fragment, win_app/nativo strings only (front 02)\\n"')
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("\n\n".join([header] + body) + "\n", encoding="utf-8", newline="\n")
    print(f"{code}: {len(body)} entries -> {out}")
    return 0


def merge(fragment: str, target: str) -> int:
    frag = {key(e): e for e in read(Path(fragment)) if e["msgid"] and translated(e)}
    text = Path(target).read_text(encoding="utf-8")
    blocks, seen, filled = text.split("\n\n"), set(), 0
    for i, block in enumerate(blocks):
        parsed = parse_po(block) if block.strip() else []
        if len(parsed) != 1 or not parsed[0]["msgid"]:
            continue
        k = key(parsed[0])
        seen.add(k)
        if k in frag and not translated(parsed[0]):
            blocks[i] = serialize({**parsed[0], "msgstr": frag[k]["msgstr"]}) + ("\n" if block.endswith("\n") else "")
            filled += 1
    absent = [serialize(e) for k, e in frag.items() if k not in seen]
    out = "\n\n".join(blocks)
    if absent:
        out = out.rstrip("\n") + "\n\n" + "\n\n".join(absent) + "\n"
    Path(target).write_text(out, encoding="utf-8", newline="\n")
    print(f"{target}: {filled} filled, {len(absent)} appended")
    return 0


def fill(fragment: str, source: str) -> int:
    """Copy translations from another catalogue (e.g. front 05's) into the fragment's empty entries."""
    src = {key(e): e for e in read(Path(source)) if e["msgid"] and translated(e)}
    text = Path(fragment).read_text(encoding="utf-8")
    blocks, filled = text.split("\n\n"), 0
    for i, block in enumerate(blocks):
        parsed = parse_po(block) if block.strip() else []
        if len(parsed) == 1 and parsed[0]["msgid"] and not translated(parsed[0]) and key(parsed[0]) in src:
            blocks[i] = serialize({**parsed[0], "msgstr": src[key(parsed[0])]["msgstr"]}) + ("\n" if block.endswith("\n") else "")
            filled += 1
    Path(fragment).write_text("\n\n".join(blocks), encoding="utf-8", newline="\n")
    print(f"{fragment}: {filled} filled from {source}")
    return 0


def check(fragment: str) -> int:
    entries = [e for e in read(Path(fragment)) if e["msgid"]]
    empty = [e["msgid"] for e in entries if not translated(e)]
    print(f"{fragment}: {len(entries)} entries, {len(empty)} untranslated")
    for m in empty[:10]:
        print("  -", m)
    return 1 if empty else 0


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    sys.exit({"make": make, "merge": merge, "fill": fill, "check": check}.get(cmd, lambda *a: print(__doc__) or 2)(*args))
