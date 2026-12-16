"""Atualização pelo próprio programa (botão Atualizar da interface).

A pasta do DoomResume é um clone git. Atualizar = baixar só os arquivos de código que mudaram
(git pull). Modelos, vozes, gameplay, vídeos e o seu config.yaml ficam fora do git, então nunca
são baixados de novo nem sobrescritos. As bibliotecas do Python só são reinstaladas quando o
requirements.txt muda.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import APP, RAIZ

REQUISITOS = APP / "requirements.txt"
PASTA = RAIZ  # a pasta do clone git (os testes trocam por uma temporária)


def _git(*args: str, timeout: float = 120, perguntar: bool = False) -> subprocess.CompletedProcess:
    # Nunca fica esperando senha num terminal invisível. Só a atualização (clique do usuário) pode
    # abrir a janela de login do Git; a verificação em segundo plano falha em silêncio.
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    if not perguntar:
        env["GCM_INTERACTIVE"] = "never"
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    return subprocess.run(["git", *args], cwd=PASTA, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, env=env, **extra)


def disponivel() -> str:
    """Vazio se dá para atualizar por aqui; senão, o motivo."""
    if not (PASTA / ".git").exists():
        return "Esta pasta não foi baixada com o git, então a atualização automática não funciona."
    if not shutil.which("git"):
        return "O Git não foi encontrado no PC."
    return ""


def verificar() -> dict:
    """Pergunta ao GitHub se há versão nova. Não muda nenhum arquivo."""
    motivo = disponivel()
    if motivo:
        return {"pode": False, "nova": False, "motivo": motivo}
    r = _git("fetch", "--quiet", "origin")
    if r.returncode != 0:
        return {"pode": False, "nova": False, "motivo": "Sem conexão com o GitHub agora.", "detalhe": r.stderr[-500:]}
    novidades = _git("log", "--format=%s", "HEAD..@{u}").stdout.split("\n")
    novidades = [n for n in novidades if n.strip() and not n.startswith("Merge ")]
    atras = int(_git("rev-list", "--count", "HEAD..@{u}").stdout.strip() or 0)
    return {"pode": True, "nova": atras > 0, "novidades": novidades[:15], "versao": versao()}


def versao() -> str:
    r = _git("log", "-1", "--format=%h · %cd", "--date=format:%d/%m/%Y")
    return r.stdout.strip()


def atualizar(log=print) -> dict:
    """Baixa a versão nova e, se a lista de bibliotecas mudou, instala o que falta."""
    motivo = disponivel()
    if motivo:
        return {"ok": False, "erro": motivo}
    antes = _git("rev-parse", "HEAD").stdout.strip()
    log("Baixando a versão nova…")
    r = _git("pull", "--ff-only", timeout=600, perguntar=True)
    if r.returncode != 0:
        log(r.stdout + r.stderr)
        return {"ok": False, "erro": "Não deu para atualizar sozinho (você mudou algum arquivo do programa?). "
                                     "Veja o registro em recursos/interface.log.",
                "detalhe": (r.stdout + r.stderr)[-1500:]}
    depois = _git("rev-parse", "HEAD").stdout.strip()
    mudou = _git("diff", "--name-only", antes, depois).stdout.split("\n")
    bibliotecas = any(m.endswith("requirements.txt") for m in mudou)
    if bibliotecas:
        log("A lista de bibliotecas mudou: instalando o que falta…")
        p = subprocess.run([_python(), "-m", "pip", "install", "-r", str(REQUISITOS)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=3600,
                           **({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}))
        log(p.stdout[-3000:] + p.stderr[-3000:])
        if p.returncode != 0:
            return {"ok": False, "erro": "O código foi atualizado, mas a instalação das bibliotecas falhou. "
                                         "Veja o registro em recursos/interface.log.", "reiniciar": True}
    return {"ok": True, "reiniciar": antes != depois, "bibliotecas": bibliotecas, "versao": versao()}


def _python() -> str:
    """O python.exe (com console) ao lado do pythonw.exe que abriu a interface."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def reiniciar() -> None:
    """Abre o DoomResume de novo (com o código novo). Quem chama encerra este processo depois."""
    extra = {}
    if sys.platform == "win32":
        extra["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        exe = RAIZ / "DoomResume.exe"
        if exe.exists():
            subprocess.Popen([str(exe)], cwd=RAIZ, close_fds=True, **extra)
            return
    subprocess.Popen([sys.executable, str(APP / "interface.py"), *sys.argv[1:]], cwd=RAIZ, close_fds=True, **extra)
