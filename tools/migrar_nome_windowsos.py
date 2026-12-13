#!/usr/bin/env python3
"""Prepara a troca do nome Beamer -> WindowsOS (PC e Mac). Padrao: so imprime o plano (--dry-run).

Com --aplicar faz apenas isto:
  - copia (nunca move nem apaga) settings e logs da pasta antiga para a nova, arquivo a arquivo,
    quando o destino ainda nao existe;
  - no Windows, e SO se --exe-antigo for dado: troca o valor de autostart HKCU\\...\\Run que aponta
    para o exe antigo por um que aponta para o novo, gravando a entrada antiga em um backup JSON.

Nunca mexe no firewall, em tarefas agendadas, em TCC nem em login item: imprime os comandos como
texto para o usuario rodar (firewall elevado; TCC no Mac). Idempotente: rodar de novo nao copia nem
troca nada que ja foi feito. O Beamer oficial usa a mesma pasta/nome; por isso o autostart so e
tocado quando o caminho do exe antigo e informado de forma explicita.
"""

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

OLD_NAME = "Beamer"
NEW_NAME = "WindowsOS"
MAC_BUNDLE_ID = "io.github.goblinpaul.backos"
RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
FIREWALL_RULES = (
    (f"{NEW_NAME} Receiver (TCP-In)", "TCP", 24820),
    (f"{NEW_NAME} Pairing (UDP-In)", "UDP", 24821),
    (f"{NEW_NAME} Pairing (TCP-In)", "TCP", 24821),
)
TCC = (
    ("Acessibilidade", "Accessibility"),
    ("Monitoramento de Entrada", "ListenEvent"),
    ("Gravacao de Tela", "ScreenCapture"),
)


def copyable(name: str) -> bool:
    """settings.json (+ .bak etc.), config.json legado e logs; nada de socket, lock, Runtime ou temporarios."""
    if name.startswith("."):
        return False
    return name.startswith("settings.json") or name == "config.json" or ".log" in name


def plan_copy(old_dir: Path, new_dir: Path):
    """Lista (origem, destino, acao) com acao 'copiar' ou 'ja existe'."""
    if not old_dir.is_dir():
        return []
    result = []
    for source in sorted(old_dir.iterdir()):
        if source.is_file() and copyable(source.name):
            target = new_dir / source.name
            result.append((source, target, "ja existe" if target.exists() else "copiar"))
    return result


def do_copy(items):
    for source, target, action in items:
        if action != "copiar" or target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)  # copia; a origem nunca e tocada


class WinRunKey:
    """HKCU\\...\\Run real. So usado fora dos testes."""

    def _key(self, access):
        import winreg
        return winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, access)

    def items(self):
        import winreg
        with self._key(winreg.KEY_READ) as key:
            out, index = {}, 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, index)
                except OSError:
                    return out
                out[name] = value
                index += 1

    def set(self, name, value):
        import winreg
        with self._key(winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, name):
        import winreg
        with self._key(winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path.strip().strip('"')))


def plan_autostart(run_key, old_exe: str, new_exe: str):
    """Valores Run cujo comando comeca no exe antigo. Devolve [(nome, valor_antigo, valor_novo)]."""
    found = []
    for name, value in run_key.items().items():
        text = str(value).strip()
        command = text[1:text.index('"', 1)] if text.startswith('"') and '"' in text[1:] else text.split(" ", 1)[0]
        if _norm(command) == _norm(old_exe):
            rest = text[len(command) + 2:] if text.startswith('"') else text[len(command):]
            found.append((name, value, f'"{new_exe}"{rest}'))
    return found


def do_autostart(run_key, found, backup_file: Path):
    if not found:
        return
    backup_file.parent.mkdir(parents=True, exist_ok=True)
    previous = json.loads(backup_file.read_text(encoding="utf-8")) if backup_file.exists() else []
    previous.extend({"nome": n, "valor": str(v), "em": datetime.now().isoformat(timespec="seconds")} for n, v, _ in found)
    backup_file.write_text(json.dumps(previous, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, _, new_value in found:
        run_key.set(NEW_NAME if name == OLD_NAME else name, new_value)
        if name != OLD_NAME:
            continue
        run_key.delete(name)


def firewall_text(new_exe: str, old_exe: str):
    lines = ["# PowerShell ELEVADO (o script NAO roda isto). Perfil Private, como o instalador:"]
    for name, proto, port in FIREWALL_RULES:
        lines.append(
            f"New-NetFirewallRule -DisplayName '{name}' -Direction Inbound -Protocol {proto} -LocalPort {port} "
            f"-Action Allow -Profile Private -Program '{new_exe}'"
        )
    lines.append("# So consulta: regras do exe antigo (conferir antes de apagar qualquer uma; o Beamer oficial usa o mesmo nome):")
    lines.append(
        "Get-NetFirewallApplicationFilter | Where-Object { $_.Program -eq '" + old_exe + "' } | "
        "Get-NetFirewallRule | Select-Object Name, DisplayName, Enabled"
    )
    return lines


def tcc_text():
    lines = ["# Mac (o script NAO roda isto). Conceder de novo em Ajustes > Privacidade e Seguranca:"]
    for label, service in TCC:
        lines.append(f"#   {label}  ->  tccutil reset {service} {MAC_BUNDLE_ID}")
    lines.append("# O id do bundle nao muda, entao o macOS pode manter as permissoes; o reset so se uma parar de valer.")
    return lines


def build(args, run_key=None):
    """Devolve (linhas_do_plano, acoes) onde acoes e uma lista de callables executados em --aplicar."""
    out, actions = [], []
    mac = args.plataforma == "mac"
    home = Path(args.home) if args.home else Path.home()
    if mac:
        pairs = [
            ("settings", home / "Library" / "Application Support" / OLD_NAME, home / "Library" / "Application Support" / NEW_NAME),
            ("logs", home / "Library" / "Logs" / OLD_NAME, home / "Library" / "Logs" / NEW_NAME),
        ]
    else:
        base = Path(args.localappdata) if args.localappdata else Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        pairs = [("pasta de dados", base / OLD_NAME, base / NEW_NAME)]
    for label, old_dir, new_dir in pairs:
        items = plan_copy(old_dir, new_dir)
        out.append(f"[{label}] {old_dir} -> {new_dir}" + ("" if old_dir.is_dir() else "  (pasta antiga nao existe: nada a copiar)"))
        for source, target, action in items:
            out.append(f"    {action}: {source.name}")
        actions.append(lambda items=items: do_copy(items))
    if mac:
        out.append("[login item] o app registra o proprio via SMAppService: ligar de novo em Ajustes do WindowsOS depois de abrir de /Applications.")
        out.extend(tcc_text())
        return out, actions
    new_exe = args.exe_novo or str(Path(pairs[0][2]) / f"{NEW_NAME}.exe")
    if args.exe_antigo:
        run_key = run_key if run_key is not None else WinRunKey()
        found = plan_autostart(run_key, args.exe_antigo, new_exe)
        backup = Path(args.backup_dir) / "autostart-antigo.json" if args.backup_dir else Path(pairs[0][2]) / "autostart-antigo.json"
        if found:
            for name, value, new_value in found:
                out.append(f"[autostart] Run\\{name}: trocar para o exe novo (antigo vai para {backup.name})")
        else:
            out.append("[autostart] nenhum valor Run aponta para o exe antigo (ja trocado ou inexistente)")
        actions.append(lambda: do_autostart(run_key, found, backup))
    else:
        out.append("[autostart] PULADO: passe --exe-antigo <caminho do Beamer.exe desta copia> para trocar o valor Run. "
                   "A tarefa agendada 'Beamer-<DOMINIO>-<usuario>' tambem nao e tocada: o WindowsOS cria a propria (WindowsOS-<...>) ao ligar 'iniciar com o Windows'.")
    out.append("[tarefa agendada, so texto] schtasks /query /tn \"Beamer-<DOMINIO>-<usuario>\"   (conferir se e desta copia antes de remover)")
    out.extend(firewall_text(new_exe, args.exe_antigo or str(Path(pairs[0][1]) / f"{OLD_NAME}.exe")))
    return out, actions


def main(argv=None, run_key=None, stream=None):
    stream = stream or sys.stdout
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--aplicar", action="store_true", help="executa o plano (padrao: so imprime)")
    parser.add_argument("--dry-run", action="store_true", help="padrao; aceito por clareza")
    parser.add_argument("--plataforma", choices=("windows", "mac"), default="mac" if sys.platform == "darwin" else "windows")
    parser.add_argument("--home", help="substitui o HOME (testes)")
    parser.add_argument("--localappdata", help="substitui %%LOCALAPPDATA%% (testes)")
    parser.add_argument("--exe-antigo", help="caminho do Beamer.exe desta copia; habilita a troca do autostart")
    parser.add_argument("--exe-novo", help="caminho do WindowsOS.exe (padrao: <pasta nova>/WindowsOS.exe)")
    parser.add_argument("--backup-dir", help="onde gravar autostart-antigo.json")
    args = parser.parse_args(argv)
    if args.aplicar and args.dry_run:
        parser.error("--aplicar e --dry-run se excluem")
    lines, actions = build(args, run_key)
    print(("APLICANDO" if args.aplicar else "DRY-RUN (nada sera escrito; use --aplicar)") + f": {OLD_NAME} -> {NEW_NAME}", file=stream)
    for line in lines:
        print(line, file=stream)
    if args.aplicar:
        for action in actions:
            action()
        print("feito.", file=stream)
    return 0


if __name__ == "__main__":
    sys.exit(main())
