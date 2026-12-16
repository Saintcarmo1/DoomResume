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


def testar_motor_de_vozes(cli, servidor, v: dict) -> None:
    """Página Vozes: instalar o motor, baixar os modelos e criar o catálogo (tudo de mentira)."""
    from doomresume import instalacao, vozes
    m = v["motor"]
    assert {"instalado", "gpu", "torch", "modelos", "motor_config"} <= set(m) and len(m["modelos"]) == 2, m

    feito: list = []

    class TimerFalso:  # o servidor fecharia o programa depois de abrir a janela de instalação
        def __init__(self, segundos, funcao):
            feito.append(("fechar", segundos))

        def start(self):
            pass

    orig = (instalacao.motor_instalado, instalacao.baixar_modelo, instalacao.abrir_janela_de_instalacao,
            vozes.criar_do_catalogo, vozes.liberar_llm, servidor.threading.Timer)
    try:
        instalacao.abrir_janela_de_instalacao = lambda esperar_pid, reabrir: feito.append(("janela", esperar_pid, reabrir))
        servidor.threading.Timer = TimerFalso
        assert cli.post("/api/vozes/instalar-motor").json()["ok"]
        assert feito == [("janela", os.getpid(), True), ("fechar", 1.5)], feito
        servidor.threading.Timer = orig[-1]

        instalacao.motor_instalado = lambda: False
        r = cli.post("/api/vozes/criar-catalogo")
        assert r.status_code == 400 and "Instalar motor de vozes" in r.json()["detail"], r.text
        assert cli.post("/api/vozes/criar", json={"nome": "x", "descricao": "y"}).status_code == 400

        instalacao.motor_instalado = lambda: True

        def baixar_falso(repo, nome, log, progresso):
            progresso(2_000_000_000, 4_500_000_000)
            log(f"Baixando {nome}")
            feito.append(("baixou", repo))

        def criar_falso(cfg, log, nomes=None, refazer=False, idioma=None):
            log("[1/2] narrador_animado: animado")
            log("[2/2] gamer: gamer")

        instalacao.baixar_modelo = baixar_falso
        vozes.criar_do_catalogo = criar_falso
        vozes.liberar_llm = lambda cfg: feito.append("liberou_llm")
        assert cli.post("/api/vozes/criar-catalogo").json()["tipo"] == "vozes"
        t = esperar(cli)
        assert t["estado"] == "pronto" and t["feitas"] == ["modelos", "vozes"], t
        assert t["detalhe"] == "voz 2 de 2", t
        assert [f[1] for f in feito if f[0] == "baixou"] == [
            "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"], feito
        assert "liberou_llm" in feito
        assert any("[2/2] gamer" in linha["msg"] for linha in t["linhas"]), t["linhas"]
    finally:
        (instalacao.motor_instalado, instalacao.baixar_modelo, instalacao.abrir_janela_de_instalacao,
         vozes.criar_do_catalogo, vozes.liberar_llm, servidor.threading.Timer) = orig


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
roteiro: {{url: "http://127.0.0.1:{srv.server_port}", caracteres_por_video: 200}}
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

    # refazer só uma fala do vídeo 2 (e, com um trabalho rodando, o pedido seguinte entra na fila)
    ep2 = cli.get(f"/api/projetos/{nome}").json()["lista"][1]
    assert len(ep2["narradas"]) >= 2 and ep2["narradas"][1]["inicio"] > 0, ep2["narradas"]
    assert cli.post("/api/gerar", json={"projeto": nome, "opcoes": op, "refazer": "falas", "episodios": [2]}).status_code == 400
    r1 = cli.post("/api/gerar", json={"projeto": nome, "opcoes": op, "refazer": "falas", "episodios": [2], "falas": [1]})
    r2 = cli.post("/api/gerar", json={"projeto": nome, "opcoes": op, "refazer": "video", "episodios": [1], "fila": True})
    assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
    t = esperar(cli)
    for _ in range(600):
        t = cli.get("/api/trabalho").json()
        if t["estado"] != "rodando" and not t["fila"]:
            break
        time.sleep(0.5)
    assert [h["estado"] for h in t["historico"][:2]] == ["pronto", "pronto"], t["historico"]
    p = cli.get(f"/api/projetos/{nome}").json()
    assert p["videos"] == 2 and p["lista"][1]["narradas"][0] == ep2["narradas"][0], p["lista"][1]["narradas"]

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
    testar_motor_de_vozes(cli, servidor, v)

    assert cli.get("/arquivos/../config.yaml").status_code == 404
    srv.shutdown()
    print("OK interface: material, roteiros, edição, vídeos e troca de gameplay")


if __name__ == "__main__":
    main()
