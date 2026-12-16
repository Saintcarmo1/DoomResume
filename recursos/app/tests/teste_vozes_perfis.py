"""Testa banco de vozes e perfis de personalidade sem GPU (o Qwen3-TTS é simulado com espeak).

  python recursos/app/tests/teste_vozes_perfis.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import HTTPServer
from pathlib import Path

import soundfile as sf

APP = Path(__file__).resolve().parent.parent  # recursos/app
RAIZ = APP.parent.parent  # pasta do DoomResume.exe
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

from doomresume import personalidades, vozes  # noqa: E402
from doomresume.config import carregar  # noqa: E402
from doomresume.roteirista import Roteirista  # noqa: E402
from teste_ponta_a_ponta import OllamaFalso  # noqa: E402


class ProjetistaFalso:
    """Simula o VoiceDesign: fala o texto com o espeak e guarda as instruções recebidas."""

    def __init__(self):
        self.instrucoes = []

    def projetar(self, texto, instrucao, idioma=None):
        self.instrucoes.append(instrucao)
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "x.wav"
            subprocess.run(["espeak-ng", "-v", "pt-br", "-w", str(arq), texto], check=True)
            audio, sr = sf.read(arq, dtype="float32")
        return audio, sr

    def liberar(self):
        pass


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    vozes.BANCO = tmp / "vozes"
    vozes.MINHAS = vozes.BANCO / "minhas.yaml"
    personalidades.PASTA_PERFIS = tmp / "perfis"

    # catálogo de vozes
    cat = vozes.catalogo()
    assert len(cat) >= 20 and all(v.instrucao for v in cat), "catálogo incompleto"
    proj = ProjetistaFalso()
    feitas = vozes.criar_do_catalogo(["narrador_animado", "vovo"], projetista=proj, log=lambda *_: None)
    assert [v.nome for v in feitas] == ["narrador_animado", "vovo"]
    assert {v.nome for v in vozes.listar()} == {"narrador_animado", "vovo"}
    assert vozes.criar_do_catalogo(["vovo"], projetista=proj, log=lambda *_: None) == []  # já existe

    # voz nova por descrição vai para minhas.yaml
    v = vozes.criar_por_descricao("Pirata Véio", "Old pirate, raspy", projetista=proj, log=lambda *_: None)
    assert v.nome == "pirata_veio" and v.pronta
    assert "pirata_veio" in {x.nome for x in vozes.catalogo()}

    # gravação: converte, corta e guarda (texto informado para não precisar do Whisper)
    grav = tmp / "minha.m4a"
    subprocess.run(["espeak-ng", "-v", "pt-br", "-w", str(tmp / "g.wav"),
                    "Oi, essa é a minha voz gravada para o teste do banco de vozes, tudo certo."], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp / "g.wav"), str(grav)], check=True)
    g = vozes.clonar_gravacao("Minha Voz", grav, texto="Oi, essa é a minha voz.", log=lambda *_: None)
    audio, sr = sf.read(g.arquivo)
    assert sr == 24000 and g.origem == "gravacao" and len(audio) > sr * 3

    # emoção: gera uma vez, depois usa o cache; voz gravada ignora
    vv = vozes.obter("vovo")
    n = len(proj.instrucoes)
    a1, _ = vozes.referencia_com_emocao(vv, "grumpy", projetista=proj, log=lambda *_: None)
    a2, _ = vozes.referencia_com_emocao(vv, "grumpy", projetista=proj, log=lambda *_: None)
    assert a1 == a2 and a1.exists() and len(proj.instrucoes) == n + 1
    assert "grumpy" in proj.instrucoes[-1] and vv.instrucao in proj.instrucoes[-1]
    a3, _ = vozes.referencia_com_emocao(g, "grumpy", projetista=proj, log=lambda *_: None)
    assert a3 == g.arquivo

    # perfis
    prontos = personalidades.perfis_prontos()
    assert len(prontos) >= 20
    meu = personalidades.salvar_perfil({"nome": "Meu Rabugento", "tracos": ["rabugento", "nerd"],
                                        "emocao": "tedio", "intensidade": 9, "ritmo": "rapido",
                                        "bordao": "Lá vem você"})
    assert meu.id == "meu_rabugento" and meu.intensidade == 5
    c = personalidades.compilar(personalidades.obter_perfil("meu_rabugento"))
    assert "Rabugento" in c["personalidade"] and "Lá vem você" in c["personalidade"]
    assert "grumpy" in c["emocao"] and c["velocidade"] > 1.0
    try:
        personalidades.salvar_perfil({"nome": "x", "tracos": ["nao_existe"]})
        raise AssertionError("deveria recusar traço desconhecido")
    except ValueError:
        pass
    personalidades.remover_perfil("meu_rabugento")
    assert "meu_rabugento" not in {p.id for p in personalidades.todos_perfis()}

    # perfil + instruções chegam ao LLM
    recebidos = OllamaFalso.recebidos

    srv = HTTPServer(("127.0.0.1", 0), OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = carregar(sobrescrever={"roteiro": {"url": f"http://127.0.0.1:{srv.server_port}",
                                             "perfil": "tsundere",
                                             "instrucoes": "termine chamando para a parte 2"},
                                 "narracao": {"motor": "qwen"}})
    personalidades.aplicar_no_config(cfg)
    assert cfg["narracao"]["voz"] == "narradora_animada" and "tsundere" in cfg["narracao"]["emocao"]
    r = Roteirista(cfg, log=lambda *_: None)
    plano = {"titulo_serie": "S", "episodios": [{"titulo": "A", "pontos": ["p"]}]}
    r.escrever(plano, 0)
    sistema = recebidos[-1]["messages"][0]["content"]
    pedido = recebidos[-1]["messages"][1]["content"]
    assert "Personalidade do narrador" in sistema and "Tsundere" in sistema
    assert "termine chamando para a parte 2" in pedido
    srv.shutdown()

    shutil.rmtree(tmp)
    print("OK vozes e perfis")


if __name__ == "__main__":
    main()
