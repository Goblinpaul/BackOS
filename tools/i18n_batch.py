"""Split a catalogue's untranslated strings into batches for translators, and merge them back.

    python3 tools/i18n_batch.py export CODE DIR [SIZE]   # DIR/CODE-NN.json: {"i": {"en", "ctx", "note"}}
    python3 tools/i18n_batch.py import CODE FILE...      # FILE: {"i": "translation"}; fills empty msgstr only

Index i is the position in locales/CODE.po. Import refuses a translation that breaks its {fields}
and reports it; it never overwrites a string already translated.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from core import i18n  # noqa: E402
import i18n_extract as ex  # noqa: E402


def _load(code):
    path = ex.LOCALES / f"{code}.po"
    entries = i18n.parse_po(path.read_text(encoding="utf-8"))
    return path, entries, ex.header_of(entries)


def export(code, out, size=340):
    _path, entries, _h = _load(code)
    todo = [(n, e) for n, e in enumerate(entries) if e["msgid"] and not any(e["msgstr"])]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for b in range(0, len(todo), size):
        chunk = {}
        for n, e in todo[b:b + size]:
            notes = " | ".join(c[3:] for c in e["comments"] if c.startswith("#. "))
            chunk[str(n)] = {"en": e["msgid"], "ctx": e.get("msgctxt") or "", "note": notes}
        (out / f"{code}-{b // size + 1:02d}.json").write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in chunk.items()) + "\n}\n", encoding="utf-8")
    print(f"{len(todo)} strings, {-(-len(todo) // size)} batches")


def merge(code, files):
    path, entries, header = _load(code)
    template = {ex._key(e): e for e in ex.template_entries(ex.extract())}
    done = bad = 0
    for f in files:
        for n, text in json.loads(Path(f).read_text(encoding="utf-8")).items():
            e = entries[int(n)]
            if any(e["msgstr"]) or not isinstance(text, str):
                continue
            trial = dict(e, msgstr=[text])
            if ex.problems([trial], [template[ex._key(e)]], 1):
                bad += 1
                print(f"rejected {f}:{n}: {e['msgid']!r} -> {text!r}")
                continue
            e["msgstr"] = [text]
            done += 1
    path.write_text(ex.render(entries[1:] if entries and not entries[0]["msgid"] else entries, header), encoding="utf-8")
    print(f"{code}: {done} merged, {bad} rejected")


PLURALS = {
    "es": ("es", "nplurals=2; plural=(n != 1);"),
    "fr": ("fr", "nplurals=2; plural=(n > 1);"),
    "de": ("de", "nplurals=2; plural=(n != 1);"),
    "ja": ("ja", "nplurals=1; plural=0;"),
    "zh": ("zh_CN", "nplurals=1; plural=0;"),
    "ko": ("ko", "nplurals=1; plural=0;"),
    "ru": ("ru", "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);"),
}


def init(code):
    """An empty catalogue for CODE; `python3 tools/i18n_extract.py` then fills it with the template."""
    language, forms = PLURALS[code]
    path = ex.LOCALES / f"{code}.po"
    header = {"Project-Id-Version": "Beamer", "Language": language, "MIME-Version": "1.0",
              "Content-Type": "text/plain; charset=UTF-8", "Content-Transfer-Encoding": "8bit",
              "Plural-Forms": forms, "X-Beamer-Status": "draft, awaiting check"}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(ex.render([], header))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "init":
        init(sys.argv[2])
    elif cmd == "export":
        export(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 340)
    elif cmd == "import":
        merge(sys.argv[2], sys.argv[3:])
