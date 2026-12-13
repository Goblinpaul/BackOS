"""Union of two versions of one .po: every entry of both, a translation from either side kept.

    py -3 tools/i18n_union.py ours.po theirs.po out.po
    py -3 tools/i18n_union.py --git locales/pt.po      # during a merge: stage 2 (ours) + stage 3 (theirs)

Ours wins when both sides translated the same (msgctxt, msgid, msgid_plural); theirs only fills
what ours left empty or never had. Entries keep ours' order, theirs' extra ones are appended.
Run tools/i18n_extract.py afterwards: it puts the result in the template's order and drops
strings gone from the source.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from core.i18n import parse_po  # noqa: E402
from i18n_extract import _key, header_of, render  # noqa: E402


def _done(entry: dict) -> bool:
    return bool(entry["msgstr"]) and all(entry["msgstr"])


def union(ours: list[dict], theirs: list[dict]) -> tuple[list[dict], dict]:
    header = header_of(ours) or header_of(theirs)
    merged, index = [], {}
    for entry in ours:
        if entry["msgid"]:
            index[_key(entry)] = len(merged)
            merged.append(dict(entry))
    filled = added = 0
    for entry in theirs:
        if not entry["msgid"]:
            continue
        at = index.get(_key(entry))
        if at is None:
            index[_key(entry)] = len(merged)
            merged.append(dict(entry))
            added += 1
        elif not _done(merged[at]) and _done(entry):
            merged[at]["msgstr"] = list(entry["msgstr"])
            filled += 1
    return merged, {"header": header, "filled": filled, "added": added}


def _stage(path: str, n: int) -> str:
    return subprocess.run(["git", "show", f":{n}:{path}"], cwd=ROOT, check=True,
                          capture_output=True).stdout.decode("utf-8")


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--git":
        ours, theirs, out = _stage(argv[1], 2), _stage(argv[1], 3), ROOT / argv[1]
    elif len(argv) == 3:
        ours, theirs = (Path(p).read_text(encoding="utf-8") for p in argv[:2])
        out = Path(argv[2])
    else:
        print(__doc__)
        return 2
    entries, info = union(parse_po(ours), parse_po(theirs))
    out.write_text(render(entries, info["header"]), encoding="utf-8", newline="\n")
    print(f"{out.name}: {len(entries)} entries, {info['filled']} filled from theirs, {info['added']} added")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
