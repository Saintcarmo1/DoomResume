"""Testa o instalador do motor de vozes: proteção do torch com CUDA, pip com registro,
detecção e download dos modelos (com um Hugging Face falso). Não precisa de GPU nem de internet.

  python recursos/app/tests/teste_instalacao.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import types
from pathlib import Path

APP = Path(__file__).resolve().parent.parent  # recursos/app
sys.path.insert(0, str(APP))

from doomresume import instalacao  # noqa: E402

REPO = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"


def teste_protecao_torch() -> None:
    T = instalacao.travas_torch
    assert T("2.9.1+cu126", None) == ["torch==2.9.1+cu126", "torchaudio==2.9.*"]
    assert T("2.15.0+cu130", None) == ["torch==2.15.0+cu130", "torchaudio>=2.11"]
    assert T("2.9.1+cu126", "2.9.1+cu126") == ["torch==2.9.1+cu126", "torchaudio==2.9.1+cu126"]
    assert T(None, None) == []

    original = instalacao.versao_torch, instalacao.versao_de
    try:
        instalacao.versao_torch = lambda: "2.9.1+cu126"
        instalacao.versao_de = lambda _p: None
        args = instalacao.protecao_torch()
        travas = Path(args[1]).read_text(encoding="utf-8").split()
        assert args[0] == "-c" and travas == ["torch==2.9.1+cu126", "torchaudio==2.9.*"], (args, travas)
        assert args[2:] == ["--extra-index-url", "https://download.pytorch.org/whl/cu126"], args
        cmd = instalacao.comando_pip()
        assert cmd[1:4] == ["-m", "pip", "install"] and "-c" in cmd and cmd[-2] == "-r", cmd

        instalacao.versao_torch = lambda: "2.15.0"  # torch do PyPI: trava, sem índice extra
        assert instalacao.protecao_torch()[2:] == []
        instalacao.versao_torch = lambda: None  # sem torch: o pip instala o que precisar
        assert instalacao.protecao_torch() == []
    finally:
        instalacao.versao_torch, instalacao.versao_de = original

    assert instalacao.torch_usa_gpu("2.9.1+cu126")
    assert not instalacao.torch_usa_gpu("2.9.1+cpu")
    assert not instalacao.torch_usa_gpu(None) and not instalacao.torch_usa_gpu("")
    print("OK proteção do torch")


def teste_pip_com_registro() -> None:
    linhas: list[str] = []
    ok = instalacao.instalar_requisitos(linhas.append, comando=[
        sys.executable, "-c", "print('Collecting qwen-tts'); print(); print('Successfully installed qwen-tts-0.1.1')"])
    assert ok, linhas
    assert linhas[0].startswith("$ ") and linhas[1:] == ["Collecting qwen-tts", "Successfully installed qwen-tts-0.1.1"], linhas
    assert not instalacao.instalar_requisitos(lambda _m: None, comando=[sys.executable, "-c", "import sys; sys.exit(1)"])
    print("OK pip com registro")


def teste_modelos(tmp: Path) -> None:
    os.environ["HF_HUB_CACHE"] = str(tmp / "hub")
    pasta = instalacao.pasta_cache(REPO)
    assert pasta == tmp / "hub" / "models--Qwen--Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    assert not instalacao.modelo_baixado(REPO)
    assert instalacao.modelo_baixado(str(tmp))  # pasta local conta como baixado

    chamadas: list[str] = []

    def snapshot_download(repo: str, **_kw) -> str:
        """Imita o Hugging Face: blobs crescendo (com .incomplete) e o snapshot no fim."""
        chamadas.append(repo)
        p = instalacao.pasta_cache(repo)
        (p / "blobs").mkdir(parents=True, exist_ok=True)
        parcial = p / "blobs" / "abc.incomplete"
        for _ in range(4):
            with open(parcial, "ab") as f:
                f.write(b"x" * 250)
            time.sleep(0.05)
        parcial.rename(p / "blobs" / "abc")
        (p / "blobs" / "def").write_bytes(b"y" * 100)
        snap = p / "snapshots" / "1234"
        (snap / "speech_tokenizer").mkdir(parents=True)
        (snap / "model.safetensors").write_bytes(b"x")
        (snap / "speech_tokenizer" / "model.safetensors").write_bytes(b"y")
        (p / "refs").mkdir()
        (p / "refs" / "main").write_text("1234", encoding="utf-8")
        return str(snap)

    class HfApi:
        def model_info(self, repo, files_metadata=False):
            assert files_metadata
            arq = types.SimpleNamespace
            return types.SimpleNamespace(siblings=[arq(size=1000), arq(size=100), arq(size=None)])

    falso = types.ModuleType("huggingface_hub")
    falso.snapshot_download, falso.HfApi = snapshot_download, HfApi
    antes = sys.modules.get("huggingface_hub")
    sys.modules["huggingface_hub"] = falso
    try:
        log: list[str] = []
        prog: list[tuple[int, int]] = []
        assert instalacao.baixar_modelo(REPO, "o criador", log=log.append,
                                        progresso=lambda f, t: prog.append((f, t)), intervalo=0.02)
        assert chamadas == [REPO]
        assert instalacao.modelo_baixado(REPO)
        assert "(1,1 GB)" not in log[0] and log[0].startswith("Baixando o criador"), log
        assert prog and prog[-1] == (1100, 1100) and all(t == 1100 for _f, t in prog[:-1]), prog
        assert any("%" in m for m in log), log  # linhas de progresso no registro
        # Segunda vez: já está no cache, não baixa nada.
        assert not instalacao.baixar_modelo(REPO, log=log.append)
        assert chamadas == [REPO]
        # Download pela metade (sobrou .incomplete) não conta como baixado.
        (pasta / "blobs" / "zzz.incomplete").write_bytes(b"")
        assert not instalacao.modelo_baixado(REPO)
    finally:
        if antes is not None:
            sys.modules["huggingface_hub"] = antes
        else:
            del sys.modules["huggingface_hub"]

    from doomresume.config import carregar
    e = instalacao.estado(carregar())
    assert set(e) >= {"instalado", "torch", "gpu", "modelos"} and len(e["modelos"]) == 2, e
    assert {m["id"] for m in e["modelos"]} == {"design", "base"}
    del os.environ["HF_HUB_CACHE"]
    print("OK modelos (detecção e download com progresso)")


def teste_janela_de_instalacao(tmp: Path) -> None:
    """O que a janela preta faz: espera o DoomResume fechar, instala, confere e reabre."""
    feito: list[str] = []
    orig = (instalacao.instalar_requisitos, instalacao.conferir, instalacao.reabrir_doomresume, instalacao.REGISTRO)
    instalacao.instalar_requisitos = lambda log: (log("Successfully installed qwen-tts"), feito.append("pip"))[1] is None
    instalacao.conferir = lambda: (feito.append("conferir"), (True, "GPU: RTX 3060"))[1]
    instalacao.reabrir_doomresume = lambda: feito.append("reabrir")
    instalacao.REGISTRO = tmp / "instalacao.log"
    pendente_original = instalacao.PENDENTE
    instalacao.PENDENTE = tmp / "instalar_bibliotecas.pendente"
    try:
        import subprocess
        morto = subprocess.Popen([sys.executable, "-c", "pass"])
        morto.wait()
        t0 = time.time()
        assert instalacao.main(["--esperar", str(morto.pid), "--reabrir"]) == 0
        assert feito == ["pip", "conferir", "reabrir"], feito
        assert time.time() - t0 < 15
        texto = instalacao.REGISTRO.read_text(encoding="utf-8")
        assert "Successfully installed qwen-tts" in texto and "Pronto!" in texto, texto

        # Depois de uma atualização que pediu bibliotecas: sai da fila mesmo se der erro
        # (senão o DoomResume abriria a janela de novo sem parar).
        instalacao.marcar_pendente()
        assert instalacao.pendente()
        instalacao.conferir = lambda: (False, "ImportError: falso")
        import builtins
        input_original, builtins.input = builtins.input, lambda *_: ""
        try:
            assert instalacao.main(["--motivo", "atualizacao"]) == 1
        finally:
            builtins.input = input_original
        assert not instalacao.pendente()
        assert "as bibliotecas da versão nova" in instalacao.REGISTRO.read_text(encoding="utf-8")
    finally:
        instalacao.PENDENTE = pendente_original
        (instalacao.instalar_requisitos, instalacao.conferir, instalacao.reabrir_doomresume,
         instalacao.REGISTRO) = orig
    print("OK janela de instalação")


def teste_python_vazio() -> None:
    """O instalador roda instalacao.py num Python novo, sem nenhuma biblioteca: ele não pode precisar do
    yaml (que é justamente uma das coisas que ele instala). Foi o erro do setup 1.3.2."""
    import subprocess
    codigo = ("import sys; sys.modules['yaml'] = None; sys.modules['requests'] = None; sys.modules['numpy'] = None; "
              "from doomresume import instalacao as i; print(i.comando_pip(i.REQUISITOS)[-1])")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=APP, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip().endswith("requirements.txt"), r.stderr[-800:]
    print("OK instalacao.py abre num Python sem bibliotecas")


def main() -> int:
    teste_python_vazio()
    teste_protecao_torch()
    teste_pip_com_registro()
    with tempfile.TemporaryDirectory() as tmp:
        teste_modelos(Path(tmp))
        teste_janela_de_instalacao(Path(tmp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
