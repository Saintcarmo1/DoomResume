"""Etapa 3: diálogo com duas vozes, quiz no fim, ganchos/títulos sugeridos, checagem contra o
material e novos formatos de entrada (PowerPoint, fotos, página da web).

    python recursos/app/tests/teste_etapa3.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import zipfile
from http.server import HTTPServer
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

import teste_ponta_a_ponta as base  # noqa: E402
from doomresume import checagem, leitura  # noqa: E402
from doomresume.config import carregar  # noqa: E402
from doomresume.modelos import Roteiro, falas_do_quiz  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402
from doomresume.roteirista import ler_json  # noqa: E402

TMP = base.RAIZ / "saida" / "_teste_etapa3"

DIALOGO = {
    "titulo": "A planta é uma usina",
    "ganchos_extras": ["Você sabia que sua planta come luz?", "Sua samambaia é mais produtiva que você."],
    "titulos_extras": ["Planta movida a sol", "A usina verde"],
    "quiz": {"pergunta": "Onde acontece a fotossíntese?", "opcoes": ["Na raiz", "Nos cloroplastos", "No caule"],
             "correta": 1},
    "falas": [
        {"texto": "Mano, sua planta de vaso é literalmente uma usina solar.", "imagem": "chocado", "quem": "a"},
        {"texto": "Pera, usina? Tipo com chaminé e tudo?", "imagem": "", "quem": "b"},
        {"texto": "Sem chaminé: ela pega a luz do sol e transforma em comida.", "imagem": "", "quem": "a"},
        {"texto": "E onde isso acontece, no estômago da planta?", "imagem": "", "quem": "b"},
        {"texto": "Nos cloroplastos, que são tipo painéis solares verdes.", "imagem": "planta", "quem": "a"},
        {"texto": "Então a planta é um carro elétrico de 1990.", "imagem": "", "quem": "b"},
    ],
}


def teste_dialogo_quiz() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    base.preparar_assets(TMP / "assets")
    pdf = TMP / "fotossintese.pdf"
    base.criar_pdf(pdf)
    base.RESPOSTAS["falas"] = DIALOGO
    srv = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = carregar(sobrescrever={
        "saida": str(TMP / "saida"),
        "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}", "caracteres_por_video": 200,
                    "formato": "dialogo", "quiz": True},
        "narracao": {"motor": "espeak", "pausa_quiz": 2.0},
        "legendas": {"alinhamento": "proporcional"},
        "fundo": {"pasta": str(TMP / "assets" / "gameplay")},
        "imagens": {"pasta": str(TMP / "assets" / "imagens")},
        "musica": {"pasta": str(TMP / "assets" / "musica")},
        "video": {"encoder": "libx264"},
    })
    saidas = Pipeline(cfg, pdf).rodar()
    srv.shutdown()
    assert len(saidas) == 2, saidas
    pasta = TMP / "saida" / "fotossintese"
    pedido = next(c for c in base.OllamaFalso.recebidos if "ganchos_extras" in c["format"]["properties"])
    assert "quem" in pedido["format"]["properties"]["falas"]["items"]["properties"]
    assert "FORMATO DIÁLOGO" in pedido["messages"][1]["content"]

    rot = Roteiro.de_dict(ler_json(pasta / "roteiros" / "ep01.json"))
    assert rot.formato == "dialogo" and rot.dialogo and rot.quiz["correta"] == 1
    assert len(rot.ganchos) == 3 and rot.ganchos[0] == DIALOGO["falas"][0]["texto"] and len(rot.titulos) == 3

    tempos = ler_json(pasta / "ep01" / "roteiro_tempos.json")
    falas = tempos["roteiro"]["falas"]
    assert [f["tipo"] for f in falas[-2:]] == ["quiz_pergunta", "quiz_resposta"], falas[-2:]
    assert "|b:" in tempos["voz"], tempos["voz"]
    espera = falas[-1]["inicio"] - falas[-2]["fim"]
    assert 1.5 < espera < 2.6, espera  # a contagem regressiva
    ass = (pasta / "ep01" / "legendas.ass").read_text(encoding="utf-8")
    assert "QuizNum" in ass and "QUIZ!" in ass and "NOS CLOROPLASTOS" in ass
    assert "&HFFE37F&" in ass.upper()  # cor de quem pergunta (#7FE3FF em BGR)
    assert "QUIZ RÁPIDO" not in ass  # a pergunta não vira legenda gigante
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(saidas[0])],
                                     capture_output=True, text=True).stdout)
    assert float(info["format"]["duration"]) >= tempos["duracao"] - 0.3

    # rodar de novo não narra de novo; desligar o quiz narra de novo sem ele
    antes = (pasta / "ep01" / "narracao.wav").stat().st_mtime
    Pipeline(cfg, pdf).rodar()
    assert (pasta / "ep01" / "narracao.wav").stat().st_mtime == antes
    cfg["roteiro"]["quiz"] = False
    srv = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    Pipeline(cfg, pdf).rodar()
    assert not any(f.get("tipo") for f in ler_json(pasta / "ep01" / "roteiro_tempos.json")["roteiro"]["falas"])
    assert len(falas_do_quiz({"pergunta": "?", "opcoes": ["a", "", "c"], "correta": 0})) == 0
    print("OK diálogo com duas vozes e quiz no fim")


def teste_checagem() -> None:
    material = "A fotossíntese ocorre nos cloroplastos. Em 1779, Jan Ingenhousz mostrou que a luz é necessária."
    r = checagem.conferir([
        "As células vegetais têm cloroplastos e fazem fotossíntese.",
        "Ingenhousz descobriu isso em 1779.",
        "Einstein provou em 1905 que mitocôndrias fazem fotossíntese.",
    ], material)
    assert r[0]["termos"] == ["células", "vegetais"] or "cloroplastos" not in r[0]["termos"], r[0]
    assert r[1]["termos"] == [], r[1]
    assert {"Einstein", "1905", "mitocôndrias"} <= set(r[2]["termos"]), r[2]
    print("OK checagem do roteiro contra o material")


def teste_entradas() -> None:
    pasta = TMP / "entradas"
    pasta.mkdir(parents=True, exist_ok=True)
    # PowerPoint mínimo: 2 slides (fora de ordem no zip) e anotações
    pptx = pasta / "aula.pptx"
    slide = '<p:sld xmlns:a="a" xmlns:p="p"><a:p><a:r><a:t>{}</a:t></a:r></a:p><a:p><a:r><a:t>{}</a:t></a:r></a:p></p:sld>'
    with zipfile.ZipFile(pptx, "w") as z:
        z.writestr("ppt/slides/slide10.xml", slide.format("Ciclo de Calvin", "Fixa o carbono no estroma &amp; produz glicose."))
        z.writestr("ppt/slides/slide2.xml", slide.format("Fotossíntese", "Transforma luz em energia química nos cloroplastos."))
        z.writestr("ppt/notesSlides/notesSlide2.xml", slide.format("Lembrar: clorofila é verde.", "2"))
    texto = leitura._pptx(pptx)
    assert texto.index("Fotossíntese") < texto.index("Ciclo de Calvin"), texto
    assert "clorofila é verde" in texto and "& produz" in texto, texto

    # fotos: o modelo de visão lê cada uma uma vez só
    fotos = pasta / "fotos"
    fotos.mkdir(exist_ok=True)
    for n in ("001.jpg", "002.jpg"):
        (fotos / n).write_bytes(b"\xff\xd8 foto falsa")
    (pasta / "caderno.fotos").write_text("001.jpg\n002.jpg\n", encoding="utf-8")
    pedidos = []

    def post(url, json=None, timeout=None):
        pedidos.append((url, json))
        r = mock.Mock(status_code=200)
        r.raise_for_status = lambda: None
        r.json = lambda: {"message": {"content": f"Texto da foto {len(pedidos)}. " + "Mitose divide a célula. " * 10}}
        return r

    cfg = {"roteiro": {"url": "http://x", "modelo_visao": "qwen3-vl:8b"}}
    with mock.patch("requests.post", side_effect=post):
        t1 = leitura.extrair_texto(pasta / "caderno.fotos", cfg, log=lambda *_: None)
        n = len(pedidos)
        t2 = leitura.extrair_texto(pasta / "caderno.fotos", cfg, log=lambda *_: None)
    assert "Texto da foto 1" in t1 and "Texto da foto 2" in t1 and t1 == t2
    assert sum(1 for u, j in pedidos[:n] if (j.get("messages") or [{}])[0].get("images")) == 2
    assert sum(1 for u, j in pedidos[n:] if (j.get("messages") or [{}])[0].get("images")) == 0  # segunda vez veio do .txt guardado
    print("OK entradas: PowerPoint e fotos do caderno")


def teste_servidor() -> None:
    import os
    import yaml
    c = TMP / "c.yaml"
    c.write_text(yaml.safe_dump({"saida": str(TMP / "srv"), "narracao": {"motor": "espeak"}}), encoding="utf-8")
    os.environ["DOOMRESUME_CONFIG"] = str(c)
    from fastapi.testclient import TestClient

    from doomresume.gui.servidor import criar_app
    cli = TestClient(criar_app())
    # fotos viram um material só
    r1 = cli.post("/api/material", content=b"\xff\xd8 a", headers={"X-Nome": "pagina%201.jpg"}).json()
    r2 = cli.post("/api/material", content=b"\xff\xd8 b", headers={"X-Nome": "pagina 2.jpg", "X-Juntar": r1["nome"]}).json()
    assert r1["nome"] == r2["nome"] and r2["fotos"] == 2 and r2["material"].endswith(".fotos"), r2
    pasta = TMP / "srv" / r1["nome"]
    assert sorted(p.name for p in (pasta / "fotos").iterdir()) == ["001.jpg", "002.jpg"]
    assert cli.get(f"/api/projetos/{r1['nome']}").json()["fotos"] == 2
    # link de página
    html = "<html><head><title>Mitose | Wiki</title></head><body><nav><p>menu menu menu menu menu menu menu</p></nav>" + \
        "<p>A mitose é a divisão celular que gera duas células filhas idênticas à célula mãe.</p>" * 6 + "</body></html>"
    resp = mock.Mock(text=html, headers={"content-type": "text/html; charset=utf-8"}, encoding="utf-8")
    resp.raise_for_status = lambda: None
    with mock.patch("requests.get", return_value=resp):
        d = cli.post("/api/material/link", json={"url": "pt.wikipedia.org/wiki/Mitose"}).json()
    assert d["nome"] == "Mitose" and d["material"] == "Mitose.md", d
    md = (TMP / "srv" / "Mitose" / "Mitose.md").read_text(encoding="utf-8")
    assert md.startswith("# Mitose") and "menu menu" not in md and "Fonte: pt.wikipedia.org" in md
    assert cli.post("/api/material/link", json={"url": ""}).status_code == 400
    # checagem pela API usa o texto.txt do projeto
    (TMP / "srv" / "Mitose" / "texto.txt").write_text(md, encoding="utf-8")
    ch = cli.post("/api/projetos/Mitose/checagem", json={"falas": ["A mitose gera duas células.", "Quem criou a meiose foi Darwin, em 1859."]}).json()
    assert ch["falas"][0]["termos"] == [] and "Darwin" in ch["falas"][1]["termos"], ch
    # editar o roteiro: quem fala e o quiz
    (TMP / "srv" / "Mitose" / "roteiros").mkdir()
    rot = {"numero": 1, "total": 1, "titulo": "Mitose", "formato": "dialogo", "falas": [
        {"texto": "Oi", "imagem": "", "quem": "a"}, {"texto": "E aí", "imagem": "", "quem": "b"}]}
    (TMP / "srv" / "Mitose" / "roteiros" / "ep01.json").write_text(json.dumps(rot), encoding="utf-8")
    q = {"pergunta": "Quantas células?", "opcoes": ["Uma", "Duas", "Três"], "correta": 1}
    assert cli.put("/api/projetos/Mitose/roteiros/1", json={"titulo": "Mitose", "falas": [
        {"texto": "Oi", "quem": "b"}, {"texto": "E aí", "quem": "x"}], "quiz": q}).status_code == 200
    salvo = json.loads((TMP / "srv" / "Mitose" / "roteiros" / "ep01.json").read_text(encoding="utf-8"))
    assert [f["quem"] for f in salvo["falas"]] == ["b", "a"] and salvo["quiz"] == q
    assert cli.put("/api/projetos/Mitose/roteiros/1", json={"titulo": "Mitose", "falas": [{"texto": "Oi"}],
                                                            "quiz": {"pergunta": "x", "opcoes": ["a"]}}).status_code == 400
    cli.put("/api/projetos/Mitose/roteiros/1", json={"titulo": "Mitose", "falas": [{"texto": "Oi"}], "quiz": {}})
    assert json.loads((TMP / "srv" / "Mitose" / "roteiros" / "ep01.json").read_text(encoding="utf-8"))["quiz"] is None
    # vozes: dá para criar ou atualizar só as escolhidas (antes recriava as 22)
    import time

    from doomresume import instalacao, vozes
    chamadas = []
    with mock.patch.object(vozes, "exigir_motor", lambda: None), mock.patch.object(vozes, "liberar_llm", lambda c: None), \
            mock.patch.object(instalacao, "baixar_modelo", lambda *a, **k: None), \
            mock.patch.object(vozes, "criar_do_catalogo", lambda **k: chamadas.append(k)):
        assert cli.post("/api/vozes/criar-catalogo", json={"nomes": ["fofoqueira"], "refazer": True}).status_code == 200
        for _ in range(100):
            if chamadas:
                break
            time.sleep(0.05)
    assert chamadas and chamadas[0]["nomes"] == ["fofoqueira"] and chamadas[0]["refazer"] is True, chamadas
    print("OK servidor: fotos, link, checagem, edição de diálogo/quiz e vozes escolhidas")


if __name__ == "__main__":
    try:
        teste_checagem()
        teste_entradas()
        teste_servidor()
        teste_dialogo_quiz()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
