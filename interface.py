"""Abre a interface do DoomResume numa janela própria.

    python interface.py            (janela própria)
    python interface.py --navegador (abre no navegador em vez da janela)

Tudo roda no seu PC: um servidor local em 127.0.0.1 e a janela mostrando ele.
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(RAIZ / "modelos" / "huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

# Aberto pelo pythonw (sem janela de terminal): o que seria impresso vai para interface.log.
if sys.stdout is None or sys.stderr is None:
    _log = open(RAIZ / "interface.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log


def porta_livre(preferida: int) -> int:
    for porta in (preferida, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", porta))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("Nenhuma porta livre")


def main() -> int:
    ap = argparse.ArgumentParser(description="Interface do DoomResume")
    ap.add_argument("--navegador", action="store_true", help="abre no navegador em vez da janela própria")
    ap.add_argument("--porta", type=int, default=8765)
    a = ap.parse_args()

    import uvicorn

    from doomresume.gui.servidor import criar_app

    porta = porta_livre(a.porta)
    url = f"http://127.0.0.1:{porta}/"
    servidor = uvicorn.Server(uvicorn.Config(criar_app(), host="127.0.0.1", port=porta, log_level="warning"))
    threading.Thread(target=servidor.run, daemon=True).start()
    while not servidor.started:
        time.sleep(0.05)
    print(f"DoomResume rodando em {url}")

    if not a.navegador:
        try:
            import webview
        except ImportError:
            print("pywebview não instalado (python -m pip install pywebview). Abrindo no navegador.")
        else:
            webview.create_window("DoomResume", url, width=1280, height=820, min_size=(980, 640),
                                  background_color="#ECE8F7")
            webview.start()
            servidor.should_exit = True
            return 0

    webbrowser.open(url)
    print("Feche esta janela (ou aperte Ctrl+C) para encerrar.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        servidor.should_exit = True
    return 0


if __name__ == "__main__":
    sys.exit(main())
