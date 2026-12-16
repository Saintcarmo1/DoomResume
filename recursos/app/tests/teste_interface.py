"""Teste da interface (servidor local) de ponta a ponta, sem GPU e sem baixar modelos.

Usa o mesmo Ollama falso, espeak-ng e gameplay sintético do teste_ponta_a_ponta, e percorre
o caminho da tela: enviar PDF, escrever roteiros, editar uma fala, gerar vídeos e trocar o gameplay.

  python recursos/app/tests/teste_interface.py
"""
from __future__ import annotations

import os
import shutil
import sys
import threading
import time
from http.server import HTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent  # recursos/app
RAIZ = APP.parent.parent  # pasta do DoomResume.exe
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

from teste_ponta_a_ponta import OllamaFalso, criar_pdf, preparar_assets  # noqa: E402

TMP = RAIZ / "saida" / "_teste_interface"


def esperar(cli, limite: float = 300) -> dict:
    fim = time.time() + limite
    while time.time() < fim:
        t = cli.get("/api/trabalho").json()
        if t["estado"] != "rodando":
            return t
        time.sleep(0.5)
    raise TimeoutError("trabalho não terminou")


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    preparar_assets(TMP / "assets")
    pdf = TMP / "fotossintese.pdf"
    criar_pdf(pdf)

    srv = HTTPServer(("127.0.0.1", 0), OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = TMP / "config_teste.yaml"
    cfg.write_text(f"""
saida: {TMP / 'saida'}
roteiro: {{url: "http://127.0.0.1:{srv.server_port}"}}
narracao: {{motor: espeak}}
legendas: {{alinhamento: proporcional}}
fundo: {{pasta: {TMP / 'assets' / 'gameplay'}}}
imagens: {{pasta: {TMP / 'assets' / 'imagens'}}}
musica: {{pasta: {TMP / 'assets' / 'musica'}}}
video: {{encoder: libx264}}
""", encoding="utf-8")
    os.environ["DOOMRESUME_CONFIG"] = str(cfg)

    from fastapi.testclient import TestClient

    from doomresume.gui import servidor
    servidor.PREFERENCIAS = TMP / "interface.json"
    cli = TestClient(servidor.criar_app())

    s = cli.get("/api/sistema").json()
    at = cli.get("/api/atualizacao").json()  # só consulta; sem internet responde pode=False
    assert "pode" in at and "nova" in at, at
    assert s["ollama"] and s["gameplay"] == 1, s
    assert cli.get("/").status_code == 200 and "DoomResume" in cli.get("/index.html").text

    info = cli.post("/api/material", content=pdf.read_bytes(), headers={"X-Nome": "fotossintese.pdf"}).json()
    nome = info["nome"]
    assert info["paginas"] == 1, info

    op = {"perfil": "tsundere", "instrucoes": "Comece com 'Para tudo!'", "estilo": "brainrot", "modo": "serie", "voz": "pm_alex", "velocidade": 1.2, "musica": True}
    r = cli.post("/api/gerar", json={"projeto": nome, "opcoes": op, "so_roteiro": True})
    assert r.status_code == 200, r.text
    t = esperar(cli)
    assert t["estado"] == "pronto", t
    assert t["feitas"][:4] == ["ler", "resumir", "planejar", "roteiros"], t["feitas"]
    p = cli.get(f"/api/projetos/{nome}").json()
    assert p["roteiros"] == 2 and p["videos"] == 0, p

    ep1 = p["lista"][0]["roteiro"]
    falas = [{"texto": f["texto"], "imagem": f["imagem"]} for f in ep1["falas"]]
    falas[0]["texto"] = "Fala trocada pela interface."
    assert cli.put(f"/api/projetos/{nome}/roteiros/1", json={"titulo": "Título novo", "falas": falas}).status_code == 200

    assert cli.post("/api/gerar", json={"projeto": nome, "opcoes": op}).status_code == 200
    t = esperar(cli)
    assert t["estado"] == "pronto", t
    p = cli.get(f"/api/projetos/{nome}").json()
    assert p["videos"] == 2, p
    assert p["lista"][0]["titulo"] == "Título novo"
    assert cli.get(p["lista"][0]["video"]).status_code == 200
    assert cli.get(p["lista"][0]["capa"]).headers["content-type"] == "image/jpeg"

    antes = (Path(servidor.pasta_projeto(nome)) / "videos").stat().st_mtime
    assert cli.post("/api/gerar", json={"projeto": nome, "opcoes": op, "refazer": "video", "episodios": [1]}).status_code == 200
    t = esperar(cli)
    assert t["estado"] == "pronto", t
    assert cli.get(f"/api/projetos/{nome}").json()["videos"] == 2
    assert (Path(servidor.pasta_projeto(nome)) / "videos").stat().st_mtime >= antes

    # personalidades: catálogo, prévia, salvar e apagar um perfil meu
    d = cli.get("/api/personalidades").json()
    assert d["disponivel"] and d["prontos"] and len(d["grupos"]) >= 3, d.keys()
    traco = d["grupos"][0]["tracos"][0]["id"]
    meu = {"nome": "Teste da interface", "tracos": [traco], "intensidade": 4, "ritmo": "rapido",
           "girias": 2, "humor": 2, "bordao": "Bora!", "descricao_livre": "fala de teste"}
    prev = cli.post("/api/personalidades/previa", json=meu).json()
    assert prev["personalidade"], prev
    salvo = cli.put("/api/personalidades", json=meu).json()
    assert salvo["id"] and salvo["nome"] == "Teste da interface", salvo
    assert any(p["id"] == salvo["id"] for p in cli.get("/api/personalidades").json()["meus"])
    assert cli.put("/api/personalidades", json={**meu, "tracos": ["nao_existe"]}).status_code == 400
    assert cli.delete(f"/api/personalidades/{salvo['id']}").status_code == 200
    assert not any(p["id"] == salvo["id"] for p in cli.get("/api/personalidades").json()["meus"])
    v = cli.get("/api/vozes").json()
    assert v["disponivel"] and v["vozes"], v

    assert cli.get("/arquivos/../config.yaml").status_code == 404
    srv.shutdown()
    print("OK interface: material, roteiros, edição, vídeos e troca de gameplay")


if __name__ == "__main__":
    main()
