"""Atualização pelo próprio programa (Procurar atualizações / Atualizar, na barra lateral).

A pasta do DoomResume é um clone git. O programa só atualiza para **versões publicadas**: as
releases do GitHub, marcadas com tags `vX.Y.Z`. Mudanças que entram no main entre uma versão e
outra (trabalho em andamento) não chegam no PC por este botão.

Atualizar = avançar o código até a tag da versão nova (git merge --ff-only), baixando só os
arquivos que mudaram. Modelos, vozes, gameplay, vídeos e o seu config.yaml ficam fora do git, então
nunca são baixados de novo nem sobrescritos. As bibliotecas do Python só são reinstaladas quando o
requirements.txt muda.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

from . import __version__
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


def _versao_da_tag(tag: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", tag)[:3])


def _ultima_versao() -> str:
    """A tag vX.Y.Z mais nova que existe (já baixada com fetch)."""
    tags = [t for t in _git("tag", "--list", "v*").stdout.split() if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    return max(tags, key=_versao_da_tag) if tags else ""


def _ja_tem(tag: str) -> bool:
    return _git("merge-base", "--is-ancestor", tag, "HEAD").returncode == 0


def _novidades(tag: str) -> list[str]:
    """As notas da versão (mensagem da tag); se a tag não tiver, os títulos dos commits novos."""
    if _git("cat-file", "-t", tag).stdout.strip() == "tag":
        linhas = _git("tag", "-l", "--format=%(contents:body)", tag).stdout.splitlines()
        linhas = [ln.strip().lstrip("-•* ").strip() for ln in linhas if ln.strip() and not ln.startswith("-----BEGIN")]
        if linhas:
            return linhas[:15]
    linhas = _git("log", "--no-merges", "--format=%s", f"HEAD..{tag}").stdout.splitlines()
    return [ln for ln in linhas if ln.strip()][:15]


def _numeros(versao: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", versao or "")[:3])


def verificar() -> dict:
    """Pergunta ao GitHub se há versão nova publicada. Não muda nenhum arquivo do programa."""
    base = {"pode": False, "nova": False, "versao": __version__}
    motivo = disponivel()
    if motivo:
        return {**base, "motivo": motivo}
    r = _git("fetch", "--quiet", "--tags", "--force", "origin")
    if r.returncode != 0:
        return {**base, "motivo": "Sem conexão com o GitHub agora.", "detalhe": r.stderr[-500:]}
    ultima = _ultima_versao()
    if not ultima or _ja_tem(ultima) or _numeros(ultima) <= _numeros(__version__):  # nunca "atualiza" para trás
        return {**base, "pode": True, "ultima": ultima.lstrip("v") or __version__}
    return {**base, "pode": True, "nova": True, "ultima": ultima.lstrip("v"), "novidades": _novidades(ultima)}


def atualizar(log=print) -> dict:
    """Avança para a versão publicada mais nova e, se a lista de bibliotecas mudou, instala o que falta."""
    motivo = disponivel()
    if motivo:
        return {"ok": False, "erro": motivo}
    log("Procurando a versão nova…")
    r = _git("fetch", "--quiet", "--tags", "--force", "origin", timeout=600, perguntar=True)
    if r.returncode != 0:
        log(r.stderr)
        return {"ok": False, "erro": "Sem conexão com o GitHub agora. Tente de novo daqui a pouco."}
    ultima = _ultima_versao()
    if not ultima or _ja_tem(ultima) or _numeros(ultima) <= _numeros(__version__):  # nunca "atualiza" para trás
        return {"ok": True, "reiniciar": False, "versao": __version__}
    antes = _git("rev-parse", "HEAD").stdout.strip()
    log(f"Baixando a versão {ultima}…")
    r = _git("merge", "--ff-only", "--quiet", ultima, timeout=600)
    if r.returncode != 0:
        log(r.stdout + r.stderr)
        return {"ok": False, "erro": "Não deu para atualizar sozinho (algum arquivo do programa foi mudado nesta pasta). "
                                     "Veja o registro em recursos/interface.log.",
                "detalhe": (r.stdout + r.stderr)[-1500:]}
    depois = _git("rev-parse", "HEAD").stdout.strip()
    mudou = _git("diff", "--name-only", antes, depois).stdout.split("\n")
    bibliotecas = any(m.endswith("requirements.txt") for m in mudou)
    if bibliotecas:
        # O pip não roda aqui dentro: no Windows ele não consegue trocar arquivos que este programa
        # aberto está usando. Ao reabrir, uma janela própria instala (com o torch da placa de vídeo
        # travado, veja instalacao.py) e abre o DoomResume de novo.
        from . import instalacao
        instalacao.marcar_pendente()
        log("A lista de bibliotecas mudou: elas serão instaladas ao reabrir o DoomResume.")
    return {"ok": True, "reiniciar": True, "bibliotecas": bibliotecas, "instalar": bibliotecas,
            "versao": ultima.lstrip("v")}


def reiniciar() -> None:
    """Abre o DoomResume de novo (com o código novo). Quem chama encerra este processo depois.
    Se a versão nova pediu bibliotecas, abre antes a janela que instala (ela reabre o DoomResume)."""
    from . import instalacao
    if instalacao.pendente():
        instalacao.abrir_janela_de_instalacao(esperar_pid=os.getpid(), reabrir=True, motivo="atualizacao")
        return
    extra = {}
    if sys.platform == "win32":
        extra["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        exe = RAIZ / "DoomResume.exe"
        if exe.exists():
            subprocess.Popen([str(exe)], cwd=RAIZ, close_fds=True, **extra)
            return
    subprocess.Popen([sys.executable, str(APP / "interface.py"), *sys.argv[1:]], cwd=RAIZ, close_fds=True, **extra)
