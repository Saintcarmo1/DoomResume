"""Relatar um problema: junta num .zip o que ajuda a achar um erro (registros, configurações,
versões e o resultado do Verificar o PC). Nenhum vídeo, voz ou material de estudo vai junto, e o
nome do seu usuário do Windows é trocado por <usuario> nos textos.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from .config import RECURSOS

REGISTROS = ["interface.log", "instalador.log", "instalacao.log", "autoteste.log"]
CONFIGS = ["config.yaml", "interface.json", "favoritos.json", "biblioteca.json"]
LIMITE = 2 * 1024 * 1024  # dos registros grandes vai só o fim


def _anonimo(texto: str) -> str:
    for nome in {os.environ.get("USERNAME"), os.environ.get("USER"), Path.home().name} - {None, ""}:
        if len(nome) >= 3:
            texto = re.sub(re.escape(nome), "<usuario>", texto, flags=re.IGNORECASE)
    return texto


def _ler(arq: Path) -> str | None:
    try:
        dados = arq.read_bytes()
    except OSError:
        return None
    if len(dados) > LIMITE:
        dados = b"[...inicio cortado...]\n" + dados[-LIMITE:]
    return _anonimo(dados.decode("utf-8", errors="replace"))


def _rodar(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or r.stderr).strip()
    except Exception as e:  # noqa: BLE001
        return f"(não rodou: {e.__class__.__name__})"


def sistema() -> str:
    from . import __version__
    from .instalacao import versao_de
    linhas = [
        f"DoomResume {__version__}",
        f"Data: {time.strftime('%d/%m/%Y %H:%M')}",
        f"Windows/sistema: {platform.platform()}",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"Processador: {platform.processor() or '?'} · núcleos: {os.cpu_count()}",
    ]
    for pacote in ("torch", "qwen-tts", "kokoro", "faster-whisper", "fastapi", "pywebview", "pymupdf"):
        linhas.append(f"{pacote}: {versao_de(pacote) or 'não instalado'}")
    linhas.append("Placa: " + _rodar(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
                                      "--format=csv,noheader"]))
    linhas.append("FFmpeg: " + (_rodar(["ffmpeg", "-version"]).splitlines() or ["?"])[0] if shutil.which("ffmpeg")
                  else "FFmpeg: não encontrado")
    linhas.append("Ollama:\n" + (_rodar(["ollama", "list"]) if shutil.which("ollama") else "não encontrado"))
    try:
        livre = shutil.disk_usage(RECURSOS).free / 1024 ** 3
        linhas.append(f"Espaço livre no disco do DoomResume: {livre:.0f} GB")
    except OSError:
        pass
    return _anonimo("\n".join(linhas))


def criar(destino: Path, extra: dict | None = None, descricao: str = "") -> Path:
    """Cria o .zip em `destino` e devolve o caminho."""
    destino.mkdir(parents=True, exist_ok=True)
    arq = destino / f"DoomResume-relatorio-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
        if descricao.strip():
            z.writestr("o_que_aconteceu.txt", descricao.strip())
        z.writestr("sistema.txt", sistema())
        for nome in REGISTROS + CONFIGS:
            texto = _ler(RECURSOS / nome)
            if texto is not None:
                z.writestr(nome, texto)
        for nome, dados in (extra or {}).items():
            z.writestr(nome, _anonimo(json.dumps(dados, ensure_ascii=False, indent=2, default=str)))
    return arq
