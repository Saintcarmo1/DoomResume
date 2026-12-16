"""Motor de vozes (Qwen3-TTS): instalar as bibliotecas e baixar os modelos, mostrando o progresso.

A instalação roda numa janela própria com o DoomResume FECHADO (no Windows o pip não consegue
trocar arquivos que um programa aberto está usando) e abre o DoomResume de novo no fim.
A página Vozes faz isso pelo botão "Instalar motor de vozes"; à mão, na pasta recursos\\app:

    python -m doomresume.instalacao

`instalar_requisitos()` também serve para o atualizador: ela nunca deixa o pip trocar o torch
com CUDA (placa de vídeo) por um torch que só usa a CPU.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable

# Sem "from .config import ...": o config.py precisa do yaml, e este módulo é justamente o que instala
# o yaml e as outras bibliotecas num Python novo (o do instalador). Mesmos caminhos do config.py.
APP = Path(__file__).resolve().parent.parent   # recursos/app
RECURSOS = APP.parent
RAIZ = RECURSOS.parent

REQUISITOS = APP / "requirements.txt"
REGISTRO = RECURSOS / "instalacao.log"
PENDENTE = RECURSOS / "instalar_bibliotecas.pendente"  # o Atualizar deixa; a janela de instalação apaga
PACOTE_VOZ = "qwen_tts"
_SEM_JANELA = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


# ----------------------------------------------------------------------------- bibliotecas
def python_com_console() -> str:
    """O python.exe ao lado do pythonw.exe que abriu a interface (o pip precisa de console)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def versao_de(pacote: str) -> str | None:
    try:
        from importlib.metadata import PackageNotFoundError, version
        return version(pacote)
    except (ImportError, PackageNotFoundError):
        return None


def versao_torch() -> str | None:
    return versao_de("torch")


def torch_usa_gpu(versao: str | None = None) -> bool:
    """Pela versão instalada: no Windows o torch do PyPI só usa a CPU; o com placa de vídeo
    vem do download.pytorch.org e tem "+cu126", "+cu128" etc. no fim do número."""
    v = versao if versao is not None else versao_torch()
    if not v:
        return False
    if "+" in v:
        return "+cu" in v or "+rocm" in v
    return sys.platform.startswith("linux")  # no Linux o torch do PyPI já vem com CUDA


def travas_torch(torch: str | None, torchaudio: str | None) -> list[str]:
    """Linhas do arquivo de restrições do pip (veja protecao_torch)."""
    if not torch:
        return []
    travas = [f"torch=={torch}"]
    if torchaudio:
        travas.append(f"torchaudio=={torchaudio}")  # já instalado: fica como está
    else:
        # Até a 2.10 cada torchaudio só funciona com o torch do mesmo número (2.9.1 com 2.9.1);
        # a partir da 2.11 ele serve para qualquer torch >= 2.11. Sem isto o pip pegaria o
        # torchaudio 2.11.0, que esqueceu de declarar o torch de que precisa.
        try:
            maior, menor = (int(x) for x in torch.split("+")[0].split(".")[:2])
        except ValueError:
            return travas
        travas.append(f"torchaudio=={maior}.{menor}.*" if (maior, menor) < (2, 11) else "torchaudio>=2.11")
    return travas


def protecao_torch() -> list[str]:
    """Argumentos para o pip não trocar o torch com CUDA por um sem placa de vídeo.

    O qwen-tts pede o torchaudio, e o torchaudio mais novo do PyPI pede um torch mais novo:
    sem isso o pip "atualizaria" o torch para uma versão que só usa a CPU. Aqui o torch fica
    travado na versão instalada, o torchaudio na que combina com ele, e o pip procura também
    no servidor de onde o torch veio (ex.: 2.9.1+cu126 -> download.pytorch.org/whl/cu126)."""
    v = versao_torch()
    travas = travas_torch(v, versao_de("torchaudio"))
    if not travas:
        return []
    restricoes = Path(tempfile.gettempdir()) / "doomresume_restricoes.txt"
    restricoes.write_text("\n".join(travas) + "\n", encoding="utf-8")
    args = ["-c", str(restricoes)]
    if v and "+" in v:
        args += ["--extra-index-url", f"https://download.pytorch.org/whl/{v.split('+', 1)[1]}"]
    return args


def comando_pip(requisitos: Path = REQUISITOS) -> list[str]:
    return [python_com_console(), "-m", "pip", "install", "--disable-pip-version-check",
            *protecao_torch(), "-r", str(requisitos)]


def instalar_requisitos(log: Callable[[str], None] = print, requisitos: Path = REQUISITOS,
                        comando: list[str] | None = None) -> bool:
    """pip install -r requirements.txt (sem mexer no torch), mandando cada linha para `log`."""
    cmd = comando or comando_pip(requisitos)
    log("$ " + " ".join(Path(c).name if i == 0 else c for i, c in enumerate(cmd)))
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", bufsize=1, cwd=APP, **_SEM_JANELA)
    assert p.stdout is not None
    for linha in p.stdout:
        linha = linha.rstrip()
        if linha:
            log(linha)
    return p.wait() == 0


def motor_instalado() -> bool:
    importlib.invalidate_caches()  # enxerga o que o pip acabou de instalar
    return importlib.util.find_spec(PACOTE_VOZ) is not None


# ----------------------------------------------------------------------------- modelos
def pasta_cache(repo: str) -> Path:
    """Onde o Hugging Face guarda o modelo (recursos/modelos/huggingface/hub/models--Dono--Nome)."""
    hub = os.environ.get("HF_HUB_CACHE")
    if not hub:
        home = os.environ.get("HF_HOME") or str(Path.home() / ".cache" / "huggingface")
        hub = str(Path(home) / "hub")
    return Path(hub) / ("models--" + repo.replace("/", "--"))


def modelo_baixado(repo: str) -> bool:
    if Path(repo).is_dir():  # config apontando para uma pasta local
        return True
    pasta = pasta_cache(repo)
    ref = pasta / "refs" / "main"
    if not ref.is_file() or any((pasta / "blobs").glob("*.incomplete")):
        return False
    snap = pasta / "snapshots" / ref.read_text(encoding="utf-8").strip()
    return any(snap.glob("*.safetensors")) and any(snap.glob("speech_tokenizer/*.safetensors"))


def _tamanho(pasta: Path) -> int:
    total = 0
    for arq in pasta.rglob("*") if pasta.is_dir() else []:
        try:
            if arq.is_file() and not arq.is_symlink():
                total += arq.stat().st_size
        except OSError:
            pass
    return total


def _tamanho_no_site(repo: str) -> int:
    try:
        from huggingface_hub import HfApi
        info = HfApi().model_info(repo, files_metadata=True)
        return sum(s.size or 0 for s in info.siblings or [])
    except Exception:  # noqa: BLE001 - sem internet etc.: mostra só o que já baixou
        return 0


def gb(n: int) -> str:
    return f"{n / 1e9:.1f}".replace(".", ",")


def baixar_modelo(repo: str, nome: str = "", log: Callable[[str], None] = print,
                  progresso: Callable[[int, int], None] | None = None, intervalo: float = 2.0) -> bool:
    """Baixa o modelo inteiro para o cache (só na primeira vez). Devolve True se baixou agora.
    `progresso(baixados, total)` é chamado a cada poucos segundos (bytes; total 0 = desconhecido)."""
    if modelo_baixado(repo):
        return False
    from huggingface_hub import snapshot_download

    nome = nome or repo.split("/")[-1]
    total = _tamanho_no_site(repo)
    log(f"Baixando {nome}" + (f" ({gb(total)} GB)" if total else "") + ". É só na primeira vez.")
    blobs = pasta_cache(repo) / "blobs"
    inicio = _tamanho(blobs)
    parar = threading.Event()
    marcos = set()

    def vigiar() -> None:
        while not parar.wait(intervalo):
            feito = _tamanho(blobs)
            try:
                if progresso:
                    progresso(feito, total)
                if total:  # uma linha no registro a cada 10%
                    marco = min(9, int(10 * feito / total))
                    if marco and marco not in marcos:
                        marcos.add(marco)
                        log(f"  {nome}: {gb(feito)} de {gb(total)} GB ({10 * marco}%)")
            except Exception:  # noqa: BLE001 - nunca derruba o download por causa da tela
                pass

    t = threading.Thread(target=vigiar, daemon=True)
    t.start()
    try:
        snapshot_download(repo)
    finally:
        parar.set()
        t.join()
    feito = _tamanho(blobs)
    if progresso:
        progresso(feito, feito)
    log(f"  {nome}: baixado ({gb(feito - inicio if feito > inicio else feito)} GB).")
    return True


# ----------------------------------------------------------------------------- estado (página Vozes)
def estado(cfg) -> dict:
    """Resumo do motor de vozes para a página Vozes. Rápido: não importa o torch."""
    n = cfg["narracao"]
    v = versao_torch()
    return {
        "instalado": motor_instalado(),
        "torch": v,
        "gpu": torch_usa_gpu(v),
        "modelos": [
            {"id": "design", "nome": "Criador de vozes (VoiceDesign)", "repo": n["qwen_design"],
             "baixado": modelo_baixado(n["qwen_design"])},
            {"id": "base", "nome": "Narrador (Base)", "repo": n["qwen_modelo"],
             "baixado": modelo_baixado(n["qwen_modelo"])},
        ],
        "motor_config": n["motor"],
    }


# ----------------------------------------------------------------------------- janela de instalação
def marcar_pendente() -> None:
    """Pede a instalação das bibliotecas na próxima vez que o DoomResume abrir/reabrir."""
    PENDENTE.parent.mkdir(parents=True, exist_ok=True)
    PENDENTE.write_text(time.strftime("%d/%m/%Y %H:%M:%S"), encoding="utf-8")


def pendente() -> bool:
    return PENDENTE.exists()


def abrir_janela_de_instalacao(esperar_pid: int | None = None, reabrir: bool = True, motivo: str = "vozes") -> None:
    """Abre `python -m doomresume.instalacao` numa janela de console própria.
    Quem chama deve fechar o DoomResume logo depois (a janela espera ele fechar)."""
    cmd = [python_com_console(), "-m", "doomresume.instalacao", "--motivo", motivo]
    if esperar_pid:
        cmd += ["--esperar", str(esperar_pid)]
    if reabrir:
        cmd.append("--reabrir")
    extra = {}
    if sys.platform == "win32":
        extra["creationflags"] = subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        extra["start_new_session"] = True
    subprocess.Popen(cmd, cwd=APP, close_fds=True, **extra)


def _esperar_fechar(pid: int, limite: float = 90) -> None:
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if h:
            k.WaitForSingleObject(h, int(limite * 1000))
            k.CloseHandle(h)
    else:
        fim = time.time() + limite
        while time.time() < fim:
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.3)
    time.sleep(1.5)  # o Windows demora um pouco para soltar os arquivos


def reabrir_doomresume() -> None:
    extra = {}
    if sys.platform == "win32":
        extra["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        exe = RAIZ / "DoomResume.exe"
        if exe.exists():
            subprocess.Popen([str(exe)], cwd=RAIZ, close_fds=True, **extra)
            return
        pythonw = Path(python_com_console()).with_name("pythonw.exe")
        if pythonw.exists():
            subprocess.Popen([str(pythonw), str(APP / "interface.py")], cwd=RAIZ, close_fds=True, **extra)
            return
    subprocess.Popen([python_com_console(), str(APP / "interface.py")], cwd=RAIZ, close_fds=True,
                     start_new_session=sys.platform != "win32")


def conferir() -> tuple[bool, str]:
    """Importa o motor num processo novo (o deste ainda tem as versões antigas carregadas)."""
    teste = ("import torch, qwen_tts; "
             "print('GPU: ' + torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')")
    p = subprocess.run([python_com_console(), "-c", teste], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=APP, timeout=600, **_SEM_JANELA)
    saida = (p.stdout.strip().splitlines() or [""])[-1]
    return p.returncode == 0, saida if p.returncode == 0 else (p.stderr or p.stdout)[-1500:]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Instala o motor de vozes (Qwen3-TTS) do DoomResume.")
    ap.add_argument("--esperar", type=int, help="espera este processo (o DoomResume) fechar antes de instalar")
    ap.add_argument("--reabrir", action="store_true", help="abre o DoomResume de novo no fim")
    ap.add_argument("--motivo", choices=["vozes", "atualizacao"], default="vozes")
    a = ap.parse_args(argv)
    o_que = "o motor de vozes" if a.motivo == "vozes" else "as bibliotecas da versão nova"
    if sys.platform == "win32":
        os.system(f"title DoomResume - instalando {o_que}")  # noqa: S605
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    registro = open(REGISTRO, "a", encoding="utf-8")  # noqa: SIM115

    def log(msg: str) -> None:
        print(msg, flush=True)
        registro.write(msg + "\n")
        registro.flush()

    log(f"\n===== {time.strftime('%d/%m/%Y %H:%M:%S')} =====")
    log(f"DoomResume - instalando {o_que}" + (" (Qwen3-TTS)." if a.motivo == "vozes" else "."))
    log("Pode demorar alguns minutos. Não feche esta janela; o DoomResume abre de novo sozinho no fim.\n")
    if a.esperar:
        log("Esperando o DoomResume fechar...")
        _esperar_fechar(a.esperar)
    v = versao_torch()
    if v and not torch_usa_gpu(v):
        log(f"ATENÇÃO: o torch instalado ({v}) não usa a placa de vídeo. As vozes vão funcionar, mas bem devagar.")
    elif v:
        log(f"torch {v}: fica como está (com placa de vídeo).")

    ok = instalar_requisitos(log)
    detalhe = ""
    if ok:
        log("\nConferindo se o motor abre...")
        ok, detalhe = conferir()
        log(detalhe)
    # Sai da fila mesmo se falhar: senão o DoomResume abriria esta janela de novo sem parar.
    # (Se faltar o motor de vozes, a página Vozes mostra o botão Instalar outra vez.)
    PENDENTE.unlink(missing_ok=True)
    if ok:
        log("\nPronto! " + ("Motor de vozes instalado. Agora, na página Vozes, clique em criar as vozes."
                            if a.motivo == "vozes" else "Bibliotecas da versão nova instaladas."))
    else:
        log("\nNÃO DEU CERTO. O registro completo ficou em recursos/instalacao.log.")
        log("Mande um print desta janela ou esse arquivo para analisar.")
    registro.close()
    if a.reabrir:
        reabrir_doomresume()
    if ok:
        time.sleep(5)
    else:
        try:
            input("\nAperte Enter para fechar esta janela.")
        except EOFError:
            pass
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
