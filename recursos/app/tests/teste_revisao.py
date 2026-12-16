"""Testes dos bugs corrigidos na revisão de dez/2026 (sem GPU e sem baixar modelos).

- voz/velocidade mudou: a narração guardada é refeita (e o vídeo também);
- reescrever os roteiros: narrações e vídeos antigos não são reaproveitados;
- voz reserva (Kokoro) só é refeita quando o Qwen3-TTS fica pronto;
- Qwen3-TTS: falas que "embalam" ou cortam são detectadas;
- imagens: nome de arquivo curto não aparece em toda palavra.

  python recursos/app/tests/teste_revisao.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
from http.server import HTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
RAIZ = APP.parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

from teste_ponta_a_ponta import OllamaFalso, criar_pdf  # noqa: E402

from doomresume.config import carregar  # noqa: E402
from doomresume.montagem import achar_imagem  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402
from doomresume.tts import assinatura_cfg, precisa_renarrar  # noqa: E402
from doomresume.tts.qwen_tts import duracao_esperada, estranheza  # noqa: E402

TMP = RAIZ / "saida" / "_teste_revisao"


def teste_estranheza() -> None:
    texto = "Mano, sua planta de vaso é literalmente uma usina solar."  # 10 palavras
    esp = duracao_esperada(texto)
    assert estranheza(esp, esp) == 0
    assert estranheza(esp * 1.5, esp) == 0
    assert estranheza(120.0, esp) > 1, "embalou (2 min numa frase curta) tem que ser pego"
    assert estranheza(0.3, esp) > 1, "frase cortada tem que ser pega"
    print("OK Qwen3-TTS: falas que embalam ou cortam são detectadas")


def teste_imagens() -> None:
    pasta = TMP / "imagens"
    pasta.mkdir(parents=True)
    for nome in ("ok", "a", "gato_chocado", "dinheiro", "explosao2"):
        (pasta / f"{nome}.png").write_bytes(b"x")
    assert achar_imagem("rocket", pasta) is None, "ok.png não pode aparecer em 'rocket'"
    assert achar_imagem("casa", pasta) is None, "a.png não pode aparecer em tudo"
    assert achar_imagem("chocado", pasta).name == "gato_chocado.png"
    assert achar_imagem("dinheiro", pasta).name == "dinheiro.png"
    assert achar_imagem("explosao", pasta).name == "explosao2.png"
    assert achar_imagem("ok", pasta).name == "ok.png"
    print("OK imagens: palavra-chave casa com o nome certo")


def teste_assinatura() -> None:
    cfg = carregar(sobrescrever={"narracao": {"motor": "espeak", "velocidade": 1.1}})
    a = assinatura_cfg(cfg)
    assert not precisa_renarrar(cfg, a)
    assert not precisa_renarrar(cfg, None), "narração antiga (sem assinatura) fica como está"
    cfg["narracao"]["velocidade"] = 1.3
    assert precisa_renarrar(cfg, a)
    # Qwen pedido, mas narrado com a reserva porque o Qwen não está pronto: não refaz à toa
    q = carregar(sobrescrever={"narracao": {"motor": "qwen", "voz": "voz_que_nao_existe"}})
    reserva = assinatura_cfg(q, "kokoro", q.narracao.voz_reserva)
    assert not precisa_renarrar(q, reserva)
    print("OK assinatura da voz")


def teste_pipeline() -> None:
    srv = HTTPServer(("127.0.0.1", 0), OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pdf = TMP / "fotossintese.pdf"
    criar_pdf(pdf)

    def cfg(vel: float):
        return carregar(sobrescrever={
            "saida": str(TMP / "saida"), "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}"},
            "narracao": {"motor": "espeak", "velocidade": vel}, "legendas": {"alinhamento": "proporcional"}})

    pipe = Pipeline(cfg(1.0), pdf)
    rots = pipe.roteiros()
    pipe.narrar(rots)
    ep1 = pipe.pasta / "ep01"
    tempos = json.loads((ep1 / "roteiro_tempos.json").read_text(encoding="utf-8"))
    assert tempos["voz"].startswith("espeak|"), tempos.get("voz")
    # um vídeo "pronto" de mentira e as palavras da legenda: têm que sumir quando a voz mudar
    (pipe.pasta / "videos").mkdir(exist_ok=True)
    video = pipe.pasta / "videos" / "01 - teste.mp4"
    video.write_bytes(b"x")
    (ep1 / "palavras.json").write_text("[]", encoding="utf-8")
    antes = (ep1 / "narracao.wav").stat().st_mtime_ns

    # mesma voz: reaproveita
    pipe = Pipeline(cfg(1.0), pdf)
    pipe.narrar(pipe.roteiros())
    assert (ep1 / "narracao.wav").stat().st_mtime_ns == antes
    assert video.exists()

    # velocidade mudou: narra de novo e o vídeo/legendas velhos saem
    pipe = Pipeline(cfg(1.3), pdf)
    pipe.narrar(pipe.roteiros())
    assert (ep1 / "narracao.wav").stat().st_mtime_ns != antes
    assert not video.exists(), "vídeo com a voz antiga não pode ser reaproveitado"
    assert not (ep1 / "palavras.json").exists()
    print("OK voz mudou: narração refeita")

    # reescrever os roteiros: nada da narração antiga sobra (e episódio a mais some)
    video.write_bytes(b"x")
    extra = pipe.pasta / "roteiros" / "ep07.json"
    extra.write_text("{}", encoding="utf-8")
    pipe = Pipeline(cfg(1.3), pdf, refazer="roteiro")
    pipe.roteiros()
    assert not (ep1 / "narracao.wav").exists(), "narração do roteiro antigo ficou"
    assert not video.exists()
    assert not extra.exists()
    print("OK reescrever roteiros: narrações e vídeos antigos não são reaproveitados")
    srv.shutdown()


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    teste_estranheza()
    teste_imagens()
    teste_assinatura()
    teste_pipeline()
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    if not shutil.which("espeak-ng") and not shutil.which("espeak"):
        sys.exit("precisa do espeak-ng")
    subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    main()
