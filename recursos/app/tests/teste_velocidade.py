"""Geração mais rápida: voz em lote (várias falas de uma vez na GPU) e material curto sem a etapa de resumo.

    python recursos/app/tests/teste_velocidade.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from doomresume.modelos import Fala, Roteiro  # noqa: E402
from doomresume.tts import _gerar_em_lote  # noqa: E402
from doomresume.tts.qwen_tts import QwenTTS, duracao_esperada  # noqa: E402

TAXA = QwenTTS.taxa


class ModeloFalso:
    """Devolve áudio do tamanho esperado; textos com 'EMBALA' saem com 60 s (duração estranha)."""
    def __init__(self, falha_lote: bool = False):
        self.chamadas: list[list[str]] = []
        self.falha_lote = falha_lote

    def generate_voice_clone(self, text, language, voice_clone_prompt, temperature, max_new_tokens):
        textos = text if isinstance(text, list) else [text]
        self.chamadas.append(textos)
        if self.falha_lote and len(textos) > 1:
            raise RuntimeError("CUDA out of memory")
        wavs = []
        for t in textos:
            seg = 60.0 if "EMBALA" in t and len(textos) > 1 else duracao_esperada(t)
            wavs.append(np.full(int(seg * TAXA), 0.1, dtype=np.float32))
        return wavs, TAXA


def motor(lote: int, falha_lote: bool = False) -> QwenTTS:
    m = object.__new__(QwenTTS)
    m.modelo, m.prompt, m.temperatura, m.lote, m.lingua = ModeloFalso(falha_lote), ["prompt"], 0.8, lote, "Portuguese"
    m.log = lambda *_: None
    return m


def teste_lote() -> None:
    textos = [f"Esta é a fala número {i} do roteiro de teste rápido." for i in range(7)]
    textos[3] = "Esta fala EMBALA e o modelo continua falando sem parar."
    m = motor(3)
    audios = m.falar_lote(textos)
    chamadas = m.modelo.chamadas
    assert [len(c) for c in chamadas] == [3, 3, 1, 1], chamadas
    assert chamadas[2] == [textos[3]], "a fala estranha é refeita sozinha"
    assert len(audios) == 7 and all(len(a) / TAXA < 10 for a in audios)

    m = motor(4, falha_lote=True)  # lote não coube na memória: segue uma por uma
    audios = m.falar_lote(textos[:5])
    assert len(audios) == 5 and m.lote == 1 and all(len(c) == 1 for c in m.modelo.chamadas[1:])

    m = motor(1)
    m.falar_lote(textos[:3])
    assert [len(c) for c in m.modelo.chamadas] == [1, 1, 1]
    print("OK voz em lote (e fallback uma por uma)")


def teste_dialogo_em_lote() -> None:
    a, b = motor(4), motor(4)
    falas = [Fala("Pergunta do aluno aqui?", quem="b"), Fala("Resposta do professor bem explicada.", quem="a"),
             Fala("E depois, o que acontece?", quem="b"), Fala("Acontece a parte mais legal.", quem="a")]
    prontos = _gerar_em_lote(falas, a, b)
    assert sorted(prontos) == [0, 1, 2, 3]
    assert a.modelo.chamadas == [[falas[1].texto, falas[3].texto]], a.modelo.chamadas
    assert b.modelo.chamadas == [[falas[0].texto, falas[2].texto]], b.modelo.chamadas
    assert _gerar_em_lote(falas, motor(1), None) == {}
    print("OK diálogo: cada voz narra o seu lote")


def teste_material_curto() -> None:
    import json
    import shutil
    import threading
    from http.server import HTTPServer
    sys.path.insert(0, str(APP / "tests"))
    import teste_ponta_a_ponta as base
    from doomresume.config import carregar
    from doomresume.pipeline import Pipeline

    tmp = base.RAIZ / "saida" / "_teste_velocidade"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    pdf = tmp / "curto.pdf"
    base.criar_pdf(pdf)
    srv = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base.OllamaFalso.recebidos.clear()
    cfg = carregar(sobrescrever={"saida": str(tmp / "saida"),
                                 "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}"}})
    Pipeline(cfg, pdf).rodar(so_roteiro=True)
    srv.shutdown()
    pedidos = [c for c in base.OllamaFalso.recebidos if "format" in c]
    assert not any("TRECHO" in c["messages"][-1]["content"] for c in pedidos), "não devia resumir"
    topicos = json.loads((tmp / "saida" / "curto" / "topicos.json").read_text(encoding="utf-8"))
    assert topicos[0]["titulo"] == "curto" and "cloroplastos" in " ".join(topicos[0]["pontos"])
    shutil.rmtree(tmp, ignore_errors=True)
    print("OK material curto vai direto para o plano")


if __name__ == "__main__":
    teste_lote()
    teste_dialogo_em_lote()
    teste_material_curto()
    print("\nTudo certo com a velocidade.")
