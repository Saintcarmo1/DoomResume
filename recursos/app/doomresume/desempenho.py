"""Gerar sem travar o PC: prioridade do processo, quantos núcleos o FFmpeg e o Whisper usam e
memória da placa de vídeo (VRAM) antes de carregar cada modelo.

Modos (config `desempenho.modo`, ou "Uso do PC enquanto gera" nas Opções avançadas):
  leve        : prioridade baixa e só um terço dos núcleos; dá para usar o PC normalmente (mais lento)
  equilibrado : prioridade abaixo do normal e sobram 2 núcleos (padrão)
  maximo      : tudo para o DoomResume (mais rápido; o PC fica pesado)
"""
from __future__ import annotations

import os
import subprocess
import sys
from contextlib import contextmanager

MODOS = ("leve", "equilibrado", "maximo")
# classes de prioridade do Windows
_NORMAL, _ABAIXO, _OCIOSA = 0x20, 0x4000, 0x40


def modo(cfg) -> str:
    try:
        m = (cfg.get("desempenho") or {}).get("modo")
    except Exception:  # noqa: BLE001
        m = None
    return m if m in MODOS else "equilibrado"


def nucleos(cfg) -> int:
    """Quantas threads o FFmpeg e o Whisper podem usar (0 = todas)."""
    total = os.cpu_count() or 4
    m = modo(cfg)
    if m == "maximo":
        return 0
    if m == "leve":
        return max(2, total // 3)
    return max(2, total - 2)


def _prioridade(classe: int) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), classe)
    except Exception:  # noqa: BLE001 - só conforto, nunca derruba o trabalho
        pass


@contextmanager
def prioridade(cfg):
    """Durante um trabalho o DoomResume (e o FFmpeg, que herda) roda com prioridade menor que os
    seus programas: o PC continua respondendo. No fim volta ao normal."""
    m = modo(cfg)
    if m != "maximo":
        _prioridade(_OCIOSA if m == "leve" else _ABAIXO)
    try:
        yield
    finally:
        if m != "maximo":
            _prioridade(_NORMAL)


def vram_livre_gb() -> float | None:
    """Memória livre da placa de vídeo em GB (None se não der para saber)."""
    try:
        import torch
        if torch.cuda.is_available():
            livre, _ = torch.cuda.mem_get_info()
            return livre / 1024 ** 3
    except Exception:  # noqa: BLE001
        pass
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return float(out.stdout.strip().splitlines()[0]) / 1024
    except Exception:  # noqa: BLE001
        return None


def garantir_vram(cfg, necessario_gb: float, o_que: str, log=print) -> None:
    """Antes de carregar um modelo na placa: se faltar memória, tira o modelo de texto do Ollama
    (que fica minutos carregado) e avisa se outro programa (jogo, navegador) estiver ocupando."""
    livre = vram_livre_gb()
    if livre is None or livre >= necessario_gb:
        return
    try:
        from .vozes import liberar_llm
        liberar_llm(cfg)
    except Exception:  # noqa: BLE001
        pass
    import time
    time.sleep(2)
    livre2 = vram_livre_gb()
    if livre2 is not None and livre2 < necessario_gb:
        log(f"AVISO: só {livre2:.1f} GB livres na placa de vídeo para {o_que} (precisa de uns {necessario_gb:.0f} GB). "
            "Feche jogos ou programas com vídeo se der erro de memória.")
