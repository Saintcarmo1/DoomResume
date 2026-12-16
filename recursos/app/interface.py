"""Abre a interface do DoomResume numa janela própria. É o que o DoomResume.exe roda.

    python recursos\\app\\interface.py              (janela própria, com terminal para ver o registro)
    python recursos\\app\\interface.py --navegador  (abre no navegador em vez da janela)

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

from doomresume.config import RECURSOS
from doomresume.inicio import preparar

# Antes de abrir o registro: na primeira vez, move um interface.log antigo para recursos/.
_avisos: list[str] = []
preparar(log=_avisos.append)

# Aberto pelo DoomResume.exe (pythonw, sem terminal): o que seria impresso vai para recursos/interface.log.
SEM_TERMINAL = sys.stdout is None or sys.stderr is None
if SEM_TERMINAL:
    _log = open(RECURSOS / "interface.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
    print(f"\n===== {time.strftime('%d/%m/%Y %H:%M:%S')} =====")

    # Sem terminal, cada ffmpeg/ffprobe abriria uma janelinha preta. Isso esconde todas.
    if sys.platform == "win32":
        import subprocess

        _popen_init = subprocess.Popen.__init__

        def _sem_janela(self, *a, **kw):
            kw["creationflags"] = kw.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
            _popen_init(self, *a, **kw)

        subprocess.Popen.__init__ = _sem_janela

for _aviso in _avisos:
    print(_aviso)


ICONE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lancador", "icone.ico")


def _id_do_app() -> None:
    """No Windows a barra de tarefas agrupava a janela com o pythonw.exe e mostrava o ícone do Python.
    Um AppUserModelID próprio separa o DoomResume e faz a barra usar o ícone da janela."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DoomResume.App")
    except Exception as e:  # noqa: BLE001
        print(f"Não deu para separar o ícone na barra de tarefas: {e}")


def _icone_na_janela(janela) -> None:
    """Põe o ícone do DoomResume (o "D" amarelo) na janela: título, barra de tarefas e Alt+Tab."""
    if sys.platform != "win32" or not os.path.exists(ICONE):
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        u.LoadImageW.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        u.FindWindowW.restype = ctypes.c_void_p
        hwnd = None
        try:
            hwnd = int(janela.native.Handle.ToInt64())  # pywebview com WinForms (o padrão no Windows)
        except Exception:  # noqa: BLE001
            hwnd = u.FindWindowW(None, "DoomResume")
        if not hwnd:
            return
        for tipo, lado in ((1, 32), (0, 16)):  # ICON_BIG, ICON_SMALL
            h = u.LoadImageW(None, ICONE, 1, lado, lado, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u.SendMessageW(hwnd, 0x0080, tipo, h)  # WM_SETICON
    except Exception as e:  # noqa: BLE001
        print(f"Não deu para pôr o ícone na janela: {e}")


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

    from doomresume import instalacao
    if instalacao.pendente():  # atualização que pediu bibliotecas novas e ainda não instalou
        print("Bibliotecas da versão nova pendentes: abrindo a janela de instalação.")
        instalacao.abrir_janela_de_instalacao(esperar_pid=os.getpid(), reabrir=True, motivo="atualizacao")
        return 0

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
            _id_do_app()
            janela = webview.create_window("DoomResume", url, width=1280, height=820, min_size=(980, 640),
                                           background_color="#ECE8F7")
            janela.events.shown += lambda *_: _icone_na_janela(janela)
            try:
                webview.start(icon=ICONE)  # o icon só vale no Linux; no Windows quem põe é _icone_na_janela
            except TypeError:  # pywebview antigo, sem o parâmetro icon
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
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()  # sem terminal, vai para interface.log
        raise
