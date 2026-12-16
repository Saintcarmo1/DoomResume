"""Transforma erros técnicos em mensagens que dizem o que aconteceu e o que fazer, em português.

O erro original (com o traceback) continua indo para recursos/interface.log; na tela aparece só a
explicação. Use `explicar(e)` em qualquer lugar que mostra um erro para quem usa o programa.
"""
from __future__ import annotations

import errno
import os
import re
import subprocess
import tempfile
from pathlib import Path

LOG = r"recursos\interface.log"


def _texto(e: BaseException) -> str:
    return f"{e.__class__.__name__}: {e}"


def _caminho(e: BaseException) -> str:
    alvo = getattr(e, "filename", None) or ""
    return str(alvo)


def sem_permissao(e: BaseException) -> bool:
    if isinstance(e, PermissionError):
        return True
    if isinstance(e, OSError) and (e.errno in (errno.EACCES, errno.EPERM) or getattr(e, "winerror", None) in (5, 1314)):
        return True
    t = str(e).lower()
    return "access is denied" in t or "acesso negado" in t or "permission denied" in t


def explicar(e: BaseException) -> str:
    """Mensagem curta e clara para a tela. Nunca levanta erro."""
    try:
        return _explicar(e)
    except Exception:  # noqa: BLE001
        return f"Algo deu errado: {e}. Os detalhes estão em {LOG}."


def _explicar(e: BaseException) -> str:
    t = _texto(e)
    baixo = t.lower()

    if sem_permissao(e):
        onde = _caminho(e)
        return ("O Windows não deixou o DoomResume gravar" + (f" em {onde}" if onde else "") + ". "
                "Isso acontece quando a pasta foi criada rodando como Administrador. "
                "Clique em Verificar o PC e depois em Consertar permissões (uma vez só); "
                "depois disso não precisa mais abrir como Administrador.")
    if isinstance(e, OSError) and (e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112)):
        return "O disco está cheio. Libere espaço (os modelos e os vídeos ficam na pasta do DoomResume) e tente de novo."
    if "out of memory" in baixo or "outofmemoryerror" in baixo or "cuda error: out of memory" in baixo:
        return ("A placa de vídeo ficou sem memória. Feche jogos, navegadores com vídeo e outros programas pesados "
                "e tente de novo. Se continuar, escolha um modelo de IA menor em Opções avançadas.")
    if "11434" in t or ("ollama" in baixo and ("connection" in baixo or "conex" in baixo or "refused" in baixo)):
        return "O Ollama não respondeu. Abra o app do Ollama (ícone da lhama perto do relógio) e tente de novo."
    m = re.search(r"model ['\"]?([\w.:/-]+)['\"]? not found", t)
    if m:
        return f"O modelo {m.group(1)} não está baixado no Ollama. Abra o Prompt de Comando e rode: ollama pull {m.group(1)}"
    if isinstance(e, FileNotFoundError) and ("ffmpeg" in baixo or "ffprobe" in baixo):
        return "O FFmpeg não foi encontrado. Instale pelo Prompt de Comando com: winget install Gyan.FFmpeg, e reabra o DoomResume."
    if isinstance(e, subprocess.CalledProcessError):
        cmd = e.cmd[0] if isinstance(e.cmd, (list, tuple)) and e.cmd else str(e.cmd)
        if "ffmpeg" in str(cmd).lower():
            return ("O FFmpeg não conseguiu montar o vídeo. Tente Trocar gameplay em Vídeos (o vídeo de fundo pode "
                    f"estar corrompido). Os detalhes estão em {LOG}.")
        return f"O programa {Path(str(cmd)).name} falhou (código {e.returncode}). Os detalhes estão em {LOG}."
    if e.__class__.__name__ in ("JSONDecodeError",) or "expecting value" in baixo or "unterminated string" in baixo:
        return ("A IA devolveu um texto quebrado (acontece às vezes). Tente de novo; "
                "se repetir, troque o modelo de IA em Opções avançadas.")
    if isinstance(e, ModuleNotFoundError):
        mod = (e.name or "").split(".")[0]
        if mod in ("qwen_tts", "torchaudio", "sox", "onnxruntime"):
            return "O motor de vozes não está instalado. Vá em Vozes e clique em Instalar."
        return (f"Falta a biblioteca {mod}. Clique em Procurar atualizações; se não resolver, rode no Prompt de "
                f"Comando: python -m pip install {mod}")
    if "huggingface" in baixo or "hf_hub" in baixo or "localentrynotfound" in baixo:
        return "Não deu para baixar os modelos de voz. Confira a internet e tente de novo (o download continua de onde parou)."
    if isinstance(e, (TimeoutError,)) or "timed out" in baixo or "read timeout" in baixo:
        return "Demorou demais para responder. Confira se o Ollama está aberto e se o PC não está muito ocupado, e tente de novo."
    msg = str(e).strip() or e.__class__.__name__
    return msg if len(msg) < 300 else msg[:300] + "…"


def pasta_gravavel(pasta: Path) -> bool:
    """Testa de verdade (criar e apagar um arquivo): as permissões do Windows não aparecem no os.access."""
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=pasta, prefix=".teste_", delete=True):
            pass
        return True
    except OSError:
        return False


def pastas_sem_permissao(pastas: list[Path]) -> list[Path]:
    """As pastas (e subpastas de primeiro nível) onde o usuário atual não consegue gravar."""
    ruins = []
    for p in pastas:
        candidatas = [p]
        if p.is_dir():
            try:
                candidatas += [s for s in p.iterdir() if s.is_dir() and not s.name.startswith(".")][:40]
            except OSError:
                pass
        for c in candidatas:
            if not pasta_gravavel(c):
                ruins.append(c)
    return ruins


def consertar_permissoes(raiz: Path) -> None:
    """Abre o pedido de Administrador do Windows (uma vez) e dá ao usuário atual permissão de
    modificar a pasta do DoomResume inteira. Depois disso não precisa mais abrir como Administrador."""
    if os.name != "nt":
        raise RuntimeError("Só no Windows.")
    usuario = os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")
    usuario = usuario.strip("\\") or os.environ.get("USERNAME", "")
    args = f'"{raiz}" /grant "{usuario}:(OI)(CI)M" /T /C /Q'
    ps = ("Start-Process -FilePath icacls -Verb RunAs -WindowStyle Hidden -Wait "
          f"-ArgumentList '{args.replace(chr(39), chr(39) * 2)}'")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                   check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
