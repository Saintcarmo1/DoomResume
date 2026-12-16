"""O teste completo (Verificar o PC > Teste completo) roda todas as etapas e escreve o resumo."""
from __future__ import annotations

import shutil
import sys
import threading
from http.server import HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from teste_ponta_a_ponta import OllamaFalso, preparar_assets

from doomresume import autoteste
from doomresume.config import carregar

TMP = Path(__file__).resolve().parent.parent.parent.parent / "saida" / "_teste_autoteste"


def main():
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    preparar_assets(TMP / "assets")
    srv = HTTPServer(("127.0.0.1", 0), OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = carregar(sobrescrever={
        "saida": str(TMP / "saida"),
        "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}", "caracteres_por_video": 5000},
        "narracao": {"motor": "espeak"},
        "legendas": {"alinhamento": "proporcional"},
        "fundo": {"pasta": str(TMP / "assets" / "gameplay")},
        "imagens": {"pasta": str(TMP / "assets" / "imagens")},
        "musica": {"pasta": str(TMP / "assets" / "musica")},
        "video": {"encoder": "libx264"},
    })
    linhas = []
    # sem internet aqui para baixar o Whisper: finge a transcrição
    with mock.patch("doomresume.alinhamento.transcrever", return_value="A fotossíntese transforma a luz do sol"):
        t = autoteste.Autoteste(cfg, log=linhas.append, pasta=TMP / "autoteste")
        try:
            res = t.rodar()
        except RuntimeError:
            print("\n".join(linhas))
            raise
    nomes = {r["nome"]: r for r in res}
    assert len(res) == 9, [r["nome"] for r in res]
    for r in res:
        assert r["estado"] in ("ok", "aviso"), r
    assert nomes["Ler PDF, Word, PowerPoint e TXT"]["detalhe"].startswith("TXT, PDF, Word, PowerPoint")
    assert "mp4" in nomes["Vídeo completo: diálogo, quiz e legendas"]["detalhe"]
    log = (TMP / "autoteste.log").read_text(encoding="utf-8")
    assert "teste completo" in log and log.count("[") >= 9
    # uma etapa quebrada vira ERRO com explicação, e o teste segue para as outras
    with mock.patch.object(autoteste.Autoteste, "ffmpeg", side_effect=FileNotFoundError("ffmpeg")), \
            mock.patch("doomresume.alinhamento.transcrever", return_value="A fotossíntese transforma a luz do sol"):
        t = autoteste.Autoteste(cfg, log=lambda *_: None, rapido=True, pasta=TMP / "autoteste")
        try:
            t.rodar()
            raise AssertionError("devia avisar do erro")
        except RuntimeError as e:
            assert "1 etapa" in str(e)
        assert any(r.estado == "erro" and "FFmpeg" in r.detalhe for r in t.resultados), [r.dict() for r in t.resultados]
        assert len(t.resultados) == 8
    srv.shutdown()
    print("OK autoteste:", ", ".join(f"{r['nome']} {r['estado']}" for r in res))


if __name__ == "__main__":
    main()
