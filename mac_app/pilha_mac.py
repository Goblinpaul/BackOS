"""Pilha de todas as threads do app do Mac sob demanda, sem root e sem reiniciar.

`kill -USR1 <pid>` despeja a pilha Python de cada thread em ~/Library/Logs/WindowsOS/pilha-<data>.txt
(faulthandler escreve do handler de sinal em C, entao funciona mesmo com a thread principal e o GIL
presos num deadlock). Existiu porque em 15/11 o app travou, foi reiniciado antes de ler e a pilha
se perdeu; `_remote_debugging` exige root.

Vigia da thread principal: desligado por padrao. Ligue com BEAMER_PILHA_VIGIA=<segundos> ou um arquivo
~/Library/Logs/WindowsOS/pilha-vigia com o numero. Um timer da thread principal renova um
faulthandler.dump_traceback_later; se a principal ficar parada mais que isso, despeja uma vez.
Desligado porque a principal para legitimamente (menus em tracking) e o handler USR1 ja cobre o caso.

Falha aberta: qualquer erro na instalacao so e logado.
"""

from __future__ import annotations

import faulthandler
import logging
import os
import signal
import sys
import time
from pathlib import Path

_pilha_file = None  # faulthandler escreve no descritor: o objeto tem de viver tanto quanto o processo
_vigia_s = None
_ativo = False


def arquivo_do_dia(directory, agora=None) -> Path:
    return Path(directory) / time.strftime("pilha-%Y-%m-%d.txt", agora or time.localtime())


def _ler_vigia(directory, environ=None):
    environ = os.environ if environ is None else environ
    texto = environ.get("BEAMER_PILHA_VIGIA")
    if texto is None:
        try:
            texto = (Path(directory) / "pilha-vigia").read_text().strip()
        except OSError:
            return None
    try:
        segundos = float(texto)
    except (TypeError, ValueError):
        return None
    return segundos if segundos > 0 else None


def install(directory, logger=None, environ=None, sig=None) -> bool:
    """Registra o handler. Devolve True se ficou ativo. Sem SIGUSR1 (Windows) desliga limpo."""
    global _pilha_file, _vigia_s, _ativo
    logger = logger or logging.getLogger("Beamer")
    sig = sig if sig is not None else getattr(signal, "SIGUSR1", None)
    if sig is None or not hasattr(faulthandler, "register"):
        return False
    try:
        Path(directory).mkdir(parents=True, exist_ok=True)
        _pilha_file = open(arquivo_do_dia(directory), "a", encoding="utf-8")
        faulthandler.register(sig, file=_pilha_file, all_threads=True, chain=False)
        _vigia_s = _ler_vigia(directory, environ)
        _ativo = True
    except (OSError, ValueError, RuntimeError):
        logger.exception("pilha_mac: nao foi possivel instalar o handler")
        return False
    logger.info("pilha_mac: kill -USR1 %d grava em %s (vigia %s)", os.getpid(), _pilha_file.name,
                f"{_vigia_s:g}s" if _vigia_s else "desligado")
    return True


def vigia_segundos():
    return _vigia_s if _ativo else None


def bater() -> None:
    """Chamar da thread principal a cada poucos segundos: rearma o despejo. Se parar de ser chamada
    por `vigia_segundos()`, faulthandler despeja todas as threads uma vez."""
    if not (_ativo and _vigia_s and _pilha_file):
        return
    try:
        faulthandler.cancel_dump_traceback_later()
        faulthandler.dump_traceback_later(_vigia_s, repeat=False, file=_pilha_file, exit=False)
    except (OSError, ValueError, RuntimeError):
        pass


def iniciar_vigia(agendar, logger=None) -> bool:
    """`agendar(atraso_s, funcao)` roda `funcao` na thread principal depois de `atraso_s`
    (no app: AppHelper.callLater). Ligado so se o vigia foi pedido."""
    if not (_ativo and _vigia_s):
        return False
    intervalo = max(0.5, _vigia_s / 4)

    def tic():
        bater()
        agendar(intervalo, tic)

    try:
        tic()
    except Exception:
        (logger or logging.getLogger("Beamer")).exception("pilha_mac: vigia nao iniciou")
        return False
    return True


def desligar() -> None:
    """Para testes: desfaz o que install fez."""
    global _pilha_file, _vigia_s, _ativo
    try:
        faulthandler.cancel_dump_traceback_later()
        if hasattr(faulthandler, "unregister") and getattr(signal, "SIGUSR1", None):
            faulthandler.unregister(signal.SIGUSR1)
    except (OSError, ValueError, RuntimeError):
        pass
    if _pilha_file:
        try:
            _pilha_file.close()
        except OSError:
            pass
    _pilha_file, _vigia_s, _ativo = None, None, False
