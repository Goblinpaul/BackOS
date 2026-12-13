#!/usr/bin/env python3
"""BackOS: troca o nome visivel (WindowsOS/Beamer -> BackOS) nas strings traduziveis e nos catalogos.

    python tools/backos_renomear.py            # so mostra o que mudaria (dry-run)
    python tools/backos_renomear.py --aplicar  # reescreve as fontes e os .po/.pot

So toca o texto que a pessoa le: os argumentos literais de tr/trn/trc/N_ (achados pelo ast, como
tools/i18n_extract.py) e, nos catalogos, msgid/msgid_plural/msgstr da mesma entrada, com a MESMA
transformacao, para a traducao continuar casando. Nao toca em nome de pasta, mutex, tarefa, logger,
regra de firewall, chave de config nem protocolo (esses nunca passam por tr).

Fica "Beamer" quando o texto fala do app oficial do upstream ("official Beamer") ou de um arquivo com
esse nome (Beamer.portable, Beamer.log, Beamer.exe, Beamer Tunnel.command, Beamer Secure Desktop).
Idempotente: rodar de novo nao muda nada.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ("core", "mac_app", "win_app", "win_app/nativo")
MARKERS = {"tr", "trn", "trc", "N_"}
NEW = "BackOS"
# Inicio de palavra, ou logo depois de um escape \n/\t do literal-fonte ("...\nWindowsOS's").
WORD = re.compile(r"(?:(?<=\\[nt])|(?<![A-Za-z0-9_]))(WindowsOS|Beamer)\b")
# Arquivos e o app oficial: ficam com o nome antigo.
KEEP = re.compile(r"Beamer(?=\.portable|\.log|\.exe|\.Receiver| Tunnel| Secure|Secure)|(?<=KalkmanCode\\\\)Beamer")
OFFICIAL = "official Beamer"


def transform(text: str, official: bool) -> str:
    """WindowsOS -> BackOS sempre; Beamer -> BackOS salvo arquivo protegido ou entrada do app oficial."""
    def swap(match):
        word = match.group(1)
        if word == "Beamer":
            if official or KEEP.match(text, match.start()):
                return word
        return NEW
    return WORD.sub(swap, text)


def _call_name(node) -> str | None:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _strings(node):
    if isinstance(node, ast.IfExp):
        yield from _strings(node.body)
        yield from _strings(node.orelse)
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node


def rewrite_source(path: Path) -> tuple[str, list[str]]:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    tree = ast.parse(text)
    lines = raw.split(b"\n")
    starts = [0]
    for line in lines[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    edits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or _call_name(node) not in MARKERS:
            continue
        for arg in node.args:
            for const in _strings(arg):
                if not WORD.search(const.value):
                    continue
                a = starts[const.lineno - 1] + const.col_offset
                b = starts[const.end_lineno - 1] + const.end_col_offset
                segment = raw[a:b].decode("utf-8")
                new = transform(segment, OFFICIAL in const.value)
                if new != segment:
                    edits.append((a, b, new.encode("utf-8"), segment))
    out = raw
    for a, b, new, _ in sorted(edits, reverse=True):
        out = out[:a] + new + out[b:]
    return out.decode("utf-8"), [f"{path.relative_to(ROOT)}: {seg[:90]}" for _, _, _, seg in edits]


def rewrite_po(path: Path) -> tuple[str, int]:
    text = path.read_text(encoding="utf-8")
    blocks = text.split("\n\n")
    changed = 0
    out = []
    for block in blocks:
        lines = block.split("\n")
        msgid = []
        in_id = False
        for line in lines:
            if line.startswith("msgid "):
                in_id = True
                msgid.append(line[6:].strip().strip('"'))
            elif line.startswith(("msgstr", "msgid_plural", "msgctxt")):
                in_id = False
            elif in_id and line.startswith('"'):
                msgid.append(line.strip().strip('"'))
        official = OFFICIAL in "".join(msgid)
        new_lines = []
        for line in lines:
            if line.startswith(("msgid", "msgstr", '"')) and not block.startswith('msgid ""\nmsgstr ""\n"Project'):
                new = transform(line, official)
            else:
                new = line
            new_lines.append(new)
        new_block = "\n".join(new_lines)
        changed += new_block != block
        out.append(new_block)
    return "\n\n".join(out), changed


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aplicar", action="store_true")
    args = parser.parse_args(argv)
    total = 0
    for folder in SOURCES:
        for path in sorted((ROOT / folder).glob("*.py")):
            new, edits = rewrite_source(path)
            total += len(edits)
            for edit in edits:
                print(edit)
            if edits and args.aplicar:
                path.write_bytes(new.encode("utf-8"))
    locales = ROOT / "locales"
    for path in sorted(list(locales.glob("*.po")) + list(locales.glob("*.pot")) + list(locales.glob("*/*.po"))):
        new, changed = rewrite_po(path)
        print(f"{path.relative_to(ROOT)}: {changed} entradas")
        if changed and args.aplicar:
            path.write_text(new, encoding="utf-8", newline="\n")
    print(f"{total} strings de fonte {'reescritas' if args.aplicar else 'a reescrever (dry-run)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
