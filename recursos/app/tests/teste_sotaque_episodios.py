"""Sotaque brasileiro nas vozes criadas e número de vídeos no automático (pedido do Caio, 16/12/2026).

    python recursos/app/tests/teste_sotaque_episodios.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from doomresume import vozes as V  # noqa: E402
from doomresume.config import Secao  # noqa: E402
from doomresume.roteirista import Roteirista, juntar_episodios  # noqa: E402
from doomresume.tts import qwen_tts  # noqa: E402


def teste_sotaque() -> None:
    # toda voz criada por descrição leva o sotaque brasileiro na instrução, uma vez só
    pedidas = []

    class ModeloFalso:
        def generate_voice_design(self, text, instruct, language):
            pedidas.append((text, instruct, language))
            return [np.zeros(2400, dtype=np.float32)], 24000

    p = qwen_tts.ProjetistaQwen.__new__(qwen_tts.ProjetistaQwen)
    p.modelo = ModeloFalso()
    p.projetar("oi", "Young Brazilian man.")
    p.projetar("oi", f"Young man. {qwen_tts.SOTAQUE_BR} Speaking style: calm.")
    assert pedidas[0][1].endswith(qwen_tts.SOTAQUE_BR) and pedidas[0][1].startswith("Young Brazilian man")
    assert pedidas[1][1].count("Portugal") == 1
    # o texto de referência tem marcas do português do Brasil
    t = V.TEXTO_REFERENCIA_PADRAO
    assert all(m in t.lower() for m in ("cê", "tô", "tá", "a gente", "né")), t
    assert V._texto_ref(V.Voz("x", texto_referencia=V._TEXTO_REFERENCIA_V1)) == t
    assert V._texto_ref(V.Voz("x", texto_referencia="Meu texto.")) == "Meu texto."

    # vozes criadas antes da correção aparecem como "para atualizar" e entram no criar do catálogo
    tmp = Path(tempfile.mkdtemp(prefix="doomresume_sotaque_"))
    banco_antigo, V.BANCO = V.BANCO, tmp
    try:
        velha = V.Voz("velha", instrucao="Old voice", origem="design")
        V.salvar(velha, np.zeros(10), 24000)
        meta = yaml.safe_load((velha.pasta / "voz.yaml").read_text(encoding="utf-8"))
        assert not meta.get("versao")  # versão 0 = antiga
        nova = V.Voz("nova", instrucao="New", origem="design", versao=V.VERSAO_VOZES)
        V.salvar(nova, np.zeros(10), 24000)
        gravada = V.Voz("gravada", origem="gravacao")
        V.salvar(gravada, np.zeros(10), 24000)
        assert velha.desatualizada and not nova.desatualizada and not gravada.desatualizada
        assert not V.Voz("nao_existe").desatualizada
    finally:
        V.BANCO = banco_antigo
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK sotaque brasileiro nas vozes")


def teste_episodios() -> None:
    cfg = Secao({"max_episodios": 12, "caracteres_por_video": 5000})
    r = Roteirista.__new__(Roteirista)
    r.cfg = cfg
    assert r.limite_episodios(1500) == 1      # texto pequeno = 1 vídeo (antes saíam 12)
    assert r.limite_episodios(35000) == 7
    assert r.limite_episodios(500000) == 12
    assert r.limite_episodios(None) == 12
    eps = [{"titulo": f"E{i}", "pontos": [f"p{i}a", f"p{i}b"][: 1 + i % 2]} for i in range(12)]
    juntos = juntar_episodios(eps, 3)
    assert len(juntos) == 3
    assert sorted(p for e in juntos for p in e["pontos"]) == sorted(p for e in eps for p in e["pontos"])
    assert juntar_episodios(eps[:2], 5) == eps[:2]

    # planejar no automático respeita o limite mesmo se o modelo exagerar
    class LLMFalso:
        def json(self, sistema, pedido, esquema):
            self.pedido = pedido
            return {"titulo_serie": "T", "episodios": [{"titulo": f"E{i}", "pontos": [f"p{i}"]} for i in range(12)]}

    r.cfg = Secao({"max_episodios": 12, "caracteres_por_video": 5000, "modo": "serie", "episodios": "auto",
                   "segundos_por_video": 60})
    r.llm, r.sistema, r.instrucoes = LLMFalso(), "", ""
    plano = r.planejar([{"titulo": "x", "pontos": ["a"]}], caracteres=1500)
    assert len(plano["episodios"]) == 1 and "no máximo 1 episódio " in r.llm.pedido, r.llm.pedido
    r.cfg["episodios"] = 4  # número escolhido na tela: o modelo decide exatamente esse
    plano = r.planejar([{"titulo": "x", "pontos": ["a"]}], caracteres=1500)
    assert "exatamente 4" in r.llm.pedido and len(plano["episodios"]) == 12
    print("OK número de vídeos no automático")


if __name__ == "__main__":
    teste_sotaque()
    teste_episodios()
