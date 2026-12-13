#!/usr/bin/env python3
"""Linter de dados pessoais e de ambiente hardcoded.

Varre os arquivos do git (git ls-files) e sai com 1 se achar IP de LAN/Tailscale, e-mail,
caminho de usuario, SSID ou token proibido. Os tokens proibidos (nomes reais de maquina,
usuario etc.) vivem em tools/dados_pessoais.json SO como SHA-256; nada real e escrito aqui.
A saida mostra arquivo:linha, o TIPO e o valor mascarado (nunca o valor).

Uso: checar_dados_pessoais.py [--config JSON] [--root DIR] [--json-out ARQ] [--arquivos A B ...]
"""
import argparse
import fnmatch
import hashlib
import ipaddress
import json
import re
import subprocess
import sys
from pathlib import Path

PADRAO_CONFIG = Path(__file__).with_name("dados_pessoais.json")
RE_IP = re.compile(r"(?<![\w.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\w])")
RE_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
RE_CAMINHO = re.compile(r"(?:[A-Za-z]:[\x5c/]+Users[\x5c/]+|/Users/|/home/)([^\x5c/\s\"'`<>|:*?]+)")
RE_SSID = re.compile(r"(?<![A-Za-z])ssid\s*[:=]\s*[\"']?([A-Za-z0-9][^\"'\s,;)]*)", re.IGNORECASE)
RE_TOKEN_A = re.compile(r"[a-z0-9]+")
RE_TOKEN_B = re.compile(r"[a-z0-9][a-z0-9_.-]*[a-z0-9]")
EXT_BINARIAS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".icns", ".svg", ".mo", ".dll", ".exe", ".zip",
                ".gz", ".pdf", ".ttf", ".otf", ".woff", ".woff2", ".pyc", ".bin", ".so", ".dylib", ".webp"}


def hash_token(valor):
    return hashlib.sha256(valor.strip().lower().encode("utf-8")).hexdigest()


def h8(valor):
    return hash_token(valor)[:8]


def _rede_privada(a, b, c, d):
    if max(a, b, c, d) > 255:
        return None
    if a == 10:
        return "10.x.x.x"
    if a == 172 and 16 <= b <= 31:
        return "172.x.x.x"
    if a == 192 and b == 168:
        return "192.168.x.x"
    if a == 100 and 64 <= b <= 127:
        return "100.x.x.x"
    return None


def _globs(caminho, padroes):
    return any(fnmatch.fnmatchcase(caminho, p) for p in padroes)


class Achado(dict):
    pass


INFORMATIVOS = ("ip-privado-generico", "ip-tailscale-generico")


def _ip_real(cfg, ip, partes):
    """IP e real se o hash dele, ou o do prefixo /24, esta em ips_reais_sha256 (nunca o valor)."""
    reais = set(cfg.get("ips_reais_sha256", []))
    if not reais:
        return False
    prefixo = ".".join(str(x) for x in partes[:3])
    return any(hashlib.sha256(v.encode()).hexdigest() in reais for v in (ip, prefixo))


def achados_da_linha(linha, cfg, entra=True):
    """Devolve [(tipo, mascara, hash8_do_valor)] para uma linha.

    IP privado e erro em arquivo que entra no build e, fora dele, so quando cai numa sub-rede real
    (hash em ips_reais_sha256). O resto vira "ip-privado-generico"/"ip-tailscale-generico" (informativo)."""
    saida = []
    ips_ok = set(cfg.get("ips_permitidos", []))
    for m in RE_IP.finditer(linha):
        partes = tuple(int(x) for x in m.groups())
        if m.group(0) in ips_ok:
            continue
        mascara = _rede_privada(*partes)
        if mascara:
            tipo = "ip-tailscale" if partes[0] == 100 else "ip-privado"
            if not entra and not _ip_real(cfg, m.group(0), partes):
                tipo += "-generico"
            saida.append((tipo, mascara, h8(m.group(0))))
    dominios_ok = {d.lower() for d in cfg.get("dominios_email_permitidos", [])}
    locais_ok = {d.lower() for d in cfg.get("locais_email_permitidos", [])}
    for m in RE_EMAIL.finditer(linha):
        valor = m.group(0)
        local, _, dominio = valor.rpartition("@")
        dom = dominio.lower()
        if dom.rsplit(".", 1)[-1] in cfg.get("tlds_ignorados", []):
            continue
        if dom in dominios_ok or any(dom.endswith("." + d) for d in dominios_ok) or local.lower() in locais_ok:
            continue
        saida.append(("email", "<email>", h8(valor)))
    usuarios_ok = {u.lower() for u in cfg.get("usuarios_permitidos", [])}
    usuarios_h8 = set(cfg.get("usuarios_permitidos_hash8", []))
    for m in RE_CAMINHO.finditer(linha):
        nome = m.group(1)
        if nome.lower() in usuarios_ok or h8(nome) in usuarios_h8 or nome.startswith(("%", "$", "{", "<", "~")) or nome.endswith("%"):
            continue
        saida.append(("caminho-usuario", "<caminho-de-usuario>", h8(nome)))
    ssids_ok = {s.lower() for s in cfg.get("ssids_permitidos", [])}
    for m in RE_SSID.finditer(linha):
        nome = m.group(1)
        if nome.lower() in ssids_ok or nome.startswith(("%", "$", "{", "<")):
            continue
        saida.append(("ssid", "<ssid>", h8(nome)))
    proibidos = set(cfg.get("tokens_proibidos_sha256", []))
    if proibidos:
        minimo = cfg.get("token_min_len", 4)
        minus = linha.lower()
        vistos = set()
        for rx in (RE_TOKEN_A, RE_TOKEN_B):
            for m in rx.finditer(minus):
                t = m.group(0)
                if len(t) < minimo or t in vistos:
                    continue
                vistos.add(t)
                hx = hashlib.sha256(t.encode("utf-8")).hexdigest()
                if hx in proibidos:
                    saida.append(("token-proibido", "<" + hx[:8] + ">", hx[:8]))
    return saida


def _linha_permitida(cfg, arquivo, numero, tipo, hash8):
    for r in cfg.get("linhas_permitidas", []):
        if not fnmatch.fnmatchcase(arquivo, r.get("arquivo", "*")):
            continue
        if "linha" in r and r["linha"] != numero:
            continue
        if "tipo" in r and r["tipo"] != tipo:
            continue
        if "valor_hash8" in r and r["valor_hash8"] != hash8:
            continue
        return True
    return False


def _binario(caminho):
    if caminho.suffix.lower() in EXT_BINARIAS:
        return True
    try:
        with open(caminho, "rb") as f:
            return b"\0" in f.read(8192)
    except OSError:
        return True


def varrer(root, arquivos, cfg, ignorar_caminhos_permitidos=False):
    root = Path(root)
    caminhos_ok = [] if ignorar_caminhos_permitidos else [r["padrao"] for r in cfg.get("caminhos_permitidos", [])]
    build = cfg.get("entra_no_build", [])
    fora = cfg.get("fora_do_build", [])
    achados = []
    for rel in arquivos:
        rel = rel.replace("\\", "/")
        if _globs(rel, caminhos_ok):
            continue
        caminho = root / rel
        if not caminho.is_file() or _binario(caminho):
            continue
        if caminho.stat().st_size > cfg.get("tamanho_max", 3_000_000):
            continue
        entra = _globs(rel, build) and not _globs(rel, fora)
        for tipo, mascara, hx in achados_da_linha(rel, cfg, entra):
            if tipo == "token-proibido" and not _linha_permitida(cfg, rel, 0, tipo, hx):
                achados.append(Achado(arquivo=rel, linha=0, tipo=tipo, mascara=mascara, hash8=hx, build=entra))
        texto = caminho.read_text(encoding="utf-8", errors="replace")
        for n, linha in enumerate(texto.splitlines(), 1):
            for tipo, mascara, hx in achados_da_linha(linha, cfg, entra):
                if _linha_permitida(cfg, rel, n, tipo, hx):
                    continue
                achados.append(Achado(arquivo=rel, linha=n, tipo=tipo, mascara=mascara, hash8=hx, build=entra))
    return achados


def listar_git(root):
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [p.decode("utf-8", "replace") for p in saida.split(b"\0") if p]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(PADRAO_CONFIG))
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--json-out")
    ap.add_argument("--verbose", action="store_true", help="mostra tambem os achados informativos (-generico)")
    ap.add_argument("--arquivos", nargs="*")
    ap.add_argument("--ignorar-caminhos-permitidos", action="store_true", help="auditoria: nao pula os caminhos da allowlist")
    args = ap.parse_args(argv)
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    arquivos = args.arquivos if args.arquivos is not None else listar_git(args.root)
    achados = varrer(args.root, arquivos, cfg, args.ignorar_caminhos_permitidos)
    erros = [a for a in achados if a["tipo"] not in INFORMATIVOS]
    for a in (achados if args.verbose else erros):
        print(f"{a['arquivo']}:{a['linha']}: {a['tipo']} {a['mascara']}")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(achados, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(erros)} erro(s), {len(achados) - len(erros)} informativo(s) em {len(arquivos)} arquivo(s)", file=sys.stderr)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
