"""Preparação comum a todos os pontos de entrada (interface, gerar, criar_vozes, perfis).

Chame `preparar()` antes de importar qualquer coisa que use IA: ele aponta o cache do
Hugging Face para recursos/modelos (para nada ir parar no C:) e, na primeira vez depois da
reorganização das pastas, move os arquivos do layout antigo para o lugar novo.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from .config import RAIZ, RECURSOS

MODELOS = RECURSOS / "modelos"


def _mudancas(raiz: Path, recursos: Path) -> list[tuple[Path, Path]]:
    """Layout antigo (até dez/2026) -> layout novo. Só o que ficava fora do git."""
    return [
        (raiz / "modelos", recursos / "modelos"),
        (raiz / "vozes", recursos / "vozes"),
        (raiz / "perfis", recursos / "personalidades"),
        (raiz / "assets" / "gameplay", recursos / "gameplay"),
        (raiz / "assets" / "musica", recursos / "musica"),
        (raiz / "assets" / "imagens", recursos / "imagens"),
        (raiz / "interface.json", recursos / "interface.json"),
        (raiz / "interface.log", recursos / "interface.log"),
    ]

# Pastas de código antigas: depois do git pull sobra só o cache do Python nelas.
_SOBRAS = ["doomresume", "tests", "prompts", "fonts", "assets"]


def preparar(log=print) -> None:
    try:
        migrar(log)
    except Exception as e:  # nunca impede o programa de abrir
        log(f"[organização] não deu para mover tudo para recursos/: {e}")
    cache = MODELOS / "huggingface"
    antigo = RAIZ / "modelos" / "huggingface"
    if not cache.exists() and antigo.exists():
        cache = antigo  # a mudança ainda não aconteceu (arquivo em uso): usa o lugar antigo, sem baixar de novo
    os.environ.setdefault("HF_HOME", str(cache))
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # aviso inofensivo no Windows
    os.environ.setdefault("PIP_CACHE_DIR", str(RECURSOS / "cache" / "pip"))  # nada de cache no C:
    _programas_no_path()


def _programas_no_path() -> None:
    """Git, FFmpeg e Ollama que o instalador pôs em recursos/programas (quando o PC não tinha)."""
    programas = RECURSOS / "programas"
    if not programas.is_dir():
        return
    pastas = [programas / "Git" / "cmd", programas / "Ollama"] + sorted((programas / "FFmpeg").glob("*/bin"))
    extra = [str(p) for p in pastas if p.is_dir()]
    if extra:
        os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), *extra])


def migrar(log=print, raiz: Path = RAIZ, recursos: Path = RECURSOS) -> list[str]:
    """Move o que estiver no layout antigo. Não apaga nada seu e não sobrescreve nada:
    se o destino já existe, o arquivo antigo fica onde está e é avisado no registro."""
    feitos: list[str] = []
    for origem, destino in _mudancas(raiz, recursos):
        _mover(origem, destino, feitos, log)
    for arq in list(raiz.glob("*.pdf")) + list(raiz.glob("*.docx")):
        _mover(arq, recursos / "materiais" / arq.name, feitos, log)
    for nome in _SOBRAS:
        _limpar_sobra(raiz / nome)
    if feitos:
        log(f"[organização] {len(feitos)} item(ns) movidos para a pasta recursos/.")
    return feitos


def _mover(origem: Path, destino: Path, feitos: list[str], log) -> None:
    if not origem.exists() or origem.resolve() == destino.resolve():
        return
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            # Só renomeia (mesmo disco: instantâneo, mesmo com GBs de modelos). Nunca copia: se algo
            # estiver em uso, deixa como está e tenta de novo na próxima vez que o programa abrir.
            origem.rename(destino)
        except OSError as e:
            log(f"[organização] {origem} não foi movido agora ({e.strerror}); tento de novo na próxima vez.")
            return
        feitos.append(str(destino))
        return
    if origem.is_dir() and destino.is_dir():
        for filho in list(origem.iterdir()):
            _mover(filho, destino / filho.name, feitos, log)
        try:
            origem.rmdir()  # só some se ficou vazia
        except OSError:
            pass
        return
    if origem.is_file() and destino.is_file() and origem.name in ("LEIA.txt", "catalogo.yaml"):
        origem.unlink()  # cópia antiga de um arquivo que agora vem do git
        return
    log(f"[organização] {origem} não foi movido: já existe {destino}.")


def _limpar_sobra(pasta: Path) -> None:
    """Apaga uma pasta antiga só se nela não houver nada além de cache do Python."""
    if not pasta.is_dir() or any(p.is_file() and p.suffix != ".pyc" for p in pasta.rglob("*")):
        return
    shutil.rmtree(pasta, ignore_errors=True)
