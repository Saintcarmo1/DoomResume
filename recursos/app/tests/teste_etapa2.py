"""Etapa 2 da interface: favoritos e estilos próprios (tela Novo) e a aba Imagens dos Roteiros.

  python recursos/app/tests/teste_etapa2.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

import yaml

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

TMP = Path(tempfile.mkdtemp(prefix="doomresume_etapa2_"))
(TMP / "imagens").mkdir()
(TMP / "c.yaml").write_text(yaml.safe_dump({"saida": str(TMP / "saida"), "imagens": {"pasta": str(TMP / "imagens")},
                                            "narracao": {"motor": "espeak"}}), encoding="utf-8")
os.environ["DOOMRESUME_CONFIG"] = str(TMP / "c.yaml")

from fastapi.testclient import TestClient  # noqa: E402

from doomresume import biblioteca as B  # noqa: E402
from doomresume import favoritos as F  # noqa: E402
from doomresume.gui.servidor import criar_app  # noqa: E402
from doomresume.roteirista import _sistema  # noqa: E402

# nada de mexer no recursos/ de verdade
F.ESTILOS_MEUS = TMP / "estilos"
F.ARQ_FAVORITOS = TMP / "favoritos.json"
B.ARQ = TMP / "biblioteca.json"


def teste_favoritos(cli: TestClient) -> None:
    d = cli.get("/api/favoritos").json()
    assert [f["estilo"] for f in d["favoritos"]] == ["brainrot", "fofoca", "professor_maluco"], d["favoritos"]
    assert {e["id"] for e in d["estilos"]} >= {"brainrot", "fofoca", "professor_maluco"}

    # estilo novo
    r = cli.put("/api/estilos", json={"nome": "Narrador de futebol", "texto": "Narre tudo como uma partida de futebol, com gol nas partes importantes."})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == "narrador_de_futebol" and r.json()["origem"] == "meu"
    assert "partida de futebol" in _sistema("narrador_de_futebol")
    assert "# Narrador" not in _sistema("narrador_de_futebol"), "o nome é só para a tela"
    # mesmo nome de novo: recusa em vez de sobrescrever
    assert cli.put("/api/estilos", json={"nome": "Narrador de futebol", "texto": "x" * 30}).status_code == 400
    assert cli.put("/api/estilos", json={"nome": "Brainrot", "texto": "x" * 30}).status_code == 400

    # editar um de fábrica guarda a sua versão; apagar volta ao original
    original = _sistema("fofoca")
    r = cli.put("/api/estilos", json={"id": "fofoca", "nome": "Fofoca", "texto": "Fofoca de vizinha no portão, bem exagerada."})
    assert r.json()["origem"] == "editado"
    assert "vizinha" in _sistema("fofoca")

    # favorito com o estilo novo
    lista = cli.get("/api/favoritos").json()["favoritos"]
    lista[2] = {"nome": "Futebol", "emoji": "⚽", "estilo": "narrador_de_futebol", "perfil": "tsundere", "voz": "", "velocidade": 1.2}
    r = cli.put("/api/favoritos", json={"favoritos": lista})
    assert r.status_code == 200, r.text
    assert cli.get("/api/favoritos").json()["favoritos"][2]["nome"] == "Futebol"
    # estilo em uso num favorito não pode ser apagado
    assert cli.delete("/api/estilos/narrador_de_futebol").status_code == 409
    assert cli.delete("/api/estilos/fofoca").status_code == 200  # edição de um de fábrica: volta ao original
    assert _sistema("fofoca") == original
    # esvaziar o espaço e então apagar o estilo
    lista[2] = None
    cli.put("/api/favoritos", json={"favoritos": lista})
    assert cli.get("/api/favoritos").json()["favoritos"][2] is None
    assert cli.delete("/api/estilos/narrador_de_futebol").status_code == 200
    assert cli.put("/api/favoritos", json={"favoritos": [{"nome": "x", "estilo": "nao_existe"}]}).status_code == 400

    # a tela inicial lista os estilos e o roteiro usa o escolhido
    assert "brainrot" in cli.get("/api/sistema").json()["estilos"]
    assert cli.post("/api/preferencias", json={"estilo": "fofoca"}).status_code == 200
    print("OK favoritos e estilos próprios")


def teste_imagens(cli: TestClient) -> None:
    pasta = TMP / "imagens"
    png = TMP / "x.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1", "-frames:v", "1", str(png)],
                   check=True)
    shutil.copy(png, pasta / "chocado.png")
    d = cli.post("/api/imagens/achar", json={"chaves": ["chocado", "explosao", ""]}).json()
    assert len(d["chocado"]) == 1 and d["explosao"] == [], d
    # enviar uma imagem para uma palavra que faltava, e uma segunda para a que já tinha
    r = cli.post("/api/imagens", content=png.read_bytes(), headers={"X-Chave": "Explos%C3%A3o", "X-Arquivo": "foto.png"})
    assert r.status_code == 200 and r.json()["nome"] == "explosao.png", r.text
    r = cli.post("/api/imagens", content=png.read_bytes(), headers={"X-Chave": "chocado", "X-Arquivo": "outra.PNG"})
    assert r.json()["nome"] == "chocado_2.png", r.text
    d = cli.post("/api/imagens/achar", json={"chaves": ["chocado", "explosao"]}).json()
    assert len(d["chocado"]) == 2, "a segunda imagem da mesma palavra também tem que ser usada"
    assert len(d["explosao"]) == 1
    assert cli.get(d["explosao"][0]).status_code == 200
    assert cli.get("/api/imagens/arquivo/..%2Fc.yaml").status_code == 404
    assert cli.post("/api/imagens", content=b"x", headers={"X-Chave": "a", "X-Arquivo": "a.exe"}).status_code == 400
    nomes = [i["nome"] for i in cli.get("/api/imagens").json()["imagens"]]
    assert nomes == ["chocado.png", "chocado_2.png", "explosao.png"], nomes
    print("OK aba Imagens: achar, miniatura e enviar imagem")


def teste_verificacao(cli: TestClient) -> None:
    d = cli.get("/api/verificacao").json()
    ids = {i["id"]: i for i in d["itens"]}
    assert {"ollama", "gpu", "ffmpeg", "gameplay", "musica", "imagens"} <= set(ids), ids
    assert ids["gameplay"]["estado"] == "erro" and ids["gameplay"]["acao"] == "gameplay"
    assert ids["imagens"]["estado"] == "ok" and ids["imagens"]["texto"] == "3 imagens."
    assert ids["musica"]["estado"] == "aviso"
    assert d["pronto"] is False
    print("OK verificar o PC")


def teste_biblioteca(cli: TestClient) -> None:
    from doomresume.gui.servidor import carregar
    # agora com pastas de gameplay e música próprias
    c = yaml.safe_load((TMP / "c.yaml").read_text(encoding="utf-8"))
    c["fundo"] = {"pasta": str(TMP / "gameplay")}
    c["musica"] = {"pasta": str(TMP / "musica")}
    (TMP / "c.yaml").write_text(yaml.safe_dump(c), encoding="utf-8")
    assert cli.get("/api/biblioteca/gameplay").json()["itens"] == []
    assert cli.get("/api/biblioteca/nada").status_code == 404

    video = TMP / "v.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x568:d=2",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    for nome in ("parkour.mp4", "metrô legal.mp4"):
        r = cli.post("/api/biblioteca/gameplay", content=video.read_bytes(), headers={"X-Arquivo": quote(nome)})
        assert r.status_code == 200 and r.json()["nome"] == nome, r.text
    # mesmo nome de novo: não sobrescreve
    r = cli.post("/api/biblioteca/gameplay", content=video.read_bytes(), headers={"X-Arquivo": "parkour.mp4"})
    assert r.json()["nome"] == "parkour (2).mp4", r.text
    assert cli.post("/api/biblioteca/gameplay", content=b"x", headers={"X-Arquivo": "virus.exe"}).status_code == 400
    assert cli.post("/api/biblioteca/musica", content=b"", headers={"X-Arquivo": "vazia.mp3"}).status_code == 400
    assert not list((TMP / "musica").glob("*")), "envio vazio deixou arquivo para trás"

    itens = cli.get("/api/biblioteca/gameplay").json()["itens"]
    assert [i["nome"] for i in itens] == ["metrô legal.mp4", "parkour (2).mp4", "parkour.mp4"], itens
    assert all(i["ligado"] and abs(i["duracao"] - 2) < 0.2 for i in itens), itens
    r = cli.get("/api/biblioteca/gameplay/miniatura/" + quote("metrô legal.mp4"))
    assert r.status_code == 200 and r.content[:2] == b"\xff\xd8", "miniatura não é JPEG"
    assert cli.get("/api/biblioteca/gameplay/arquivo/..%2Fc.yaml").status_code == 404

    # desligar tira do sorteio; tudo desligado volta a usar todos
    assert cli.post("/api/biblioteca/gameplay/ligar", json={"nome": "parkour.mp4", "ligado": False}).status_code == 200
    assert cli.post("/api/biblioteca/gameplay/ligar", json={"nome": "parkour (2).mp4", "ligado": False}).status_code == 200
    cfg = carregar()
    assert [a.name for a in B.arquivos(cfg, "gameplay", so_ligados=True)] == ["metrô legal.mp4"], (B.arquivos(cfg, "gameplay", so_ligados=True), B.desligados("gameplay"), B.ARQ)
    cli.post("/api/biblioteca/gameplay/ligar", json={"nome": "metrô legal.mp4", "ligado": False})
    assert len(B.arquivos(cfg, "gameplay", so_ligados=True)) == 3

    # apagar leva junto a miniatura e o "desligado"
    assert cli.delete("/api/biblioteca/gameplay/" + quote("metrô legal.mp4")).status_code == 200
    assert not (TMP / "gameplay" / "metrô legal.mp4").exists()
    assert not list((TMP / "gameplay" / ".miniaturas").glob("metr*"))
    assert "metrô legal.mp4" not in B.desligados("gameplay")
    assert cli.delete("/api/biblioteca/gameplay/nada.mp4").status_code == 404
    print("OK biblioteca")


def teste_fila() -> None:
    import threading
    import time

    from doomresume.gui.servidor import Cancelado, Trabalho
    t, ordem, fim = Trabalho(), [], []
    t.ao_terminar = lambda feito, restam=0: fim.append((feito["projeto"], feito["estado"], restam))
    soltar = threading.Event()

    def tarefa(nome, falhar=False):
        def alvo():
            ordem.append(nome)
            soltar.wait(5)
            if falhar:
                raise RuntimeError("quebrou")
        return alvo

    def esperar(cond):
        for _ in range(200):
            if cond():
                return
            time.sleep(0.02)
        raise AssertionError("demorou demais")

    assert t.iniciar("a", "videos", tarefa("a")) is None
    esperar(lambda: ordem == ["a"])
    try:
        t.iniciar("b", "videos", tarefa("b"))
        raise AssertionError("sem fila deveria recusar")
    except Exception as e:  # HTTPException 409
        assert getattr(e, "status_code", 0) == 409
    assert t.iniciar("b", "videos", tarefa("b", falhar=True), fila=True) == 1
    assert t.iniciar("c", "roteiro", tarefa("c"), fila=True) == 2
    assert t.iniciar("d", "videos", tarefa("d"), fila=True) == 3
    try:
        t.iniciar("d", "videos", tarefa("d"), fila=True)
        raise AssertionError("o mesmo material não entra duas vezes")
    except Exception as e:
        assert getattr(e, "status_code", 0) == 409
    r = t.resumo()
    assert [f["projeto"] for f in r["fila"]] == ["b", "c", "d"] and r["estado"] == "rodando"
    assert t.tirar_da_fila(r["fila"][2]["id"]) == 1 and len(t.fila) == 2
    soltar.set()  # a, depois b (erro) e c rodam sozinhos, um depois do outro
    esperar(lambda: len(t.historico) == 3 and not t.ocupado())
    assert ordem == ["a", "b", "c"], ordem
    assert [(h["projeto"], h["estado"]) for h in t.historico] == [("c", "pronto"), ("b", "erro"), ("a", "pronto")]
    assert len({h["id"] for h in t.historico}) == 3
    assert fim == [("a", "pronto", 2), ("b", "erro", 1), ("c", "pronto", 0)], fim

    # parar tudo: esvazia a fila e cancela o atual
    soltar.clear()

    def cancelavel():
        while not soltar.is_set():
            if t.cancelar:
                raise Cancelado()
            time.sleep(0.01)
    t.iniciar("e", "videos", cancelavel)
    t.iniciar("f", "videos", tarefa("f"), fila=True)
    t.tirar_da_fila()
    t.cancelar = True
    esperar(lambda: not t.ocupado())
    assert t.historico[0]["estado"] == "cancelado" and "f" not in ordem and not t.fila
    print("OK fila de trabalhos")


def teste_refazer_falas() -> None:
    import numpy as np
    import soundfile as sf

    from doomresume.gui.servidor import carregar
    from doomresume.modelos import Roteiro
    from doomresume.pipeline import Pipeline
    from doomresume.roteirista import ler_json, salvar_json
    from doomresume.tts import assinatura_cfg, criar_motor, narrar_roteiro

    cfg = carregar()
    pipe = Pipeline(cfg, TMP / "material.txt")
    ep = pipe.pasta / "ep01"
    rot = Roteiro.de_dict({"numero": 1, "total": 1, "titulo": "Teste", "falas": [
        {"texto": "Primeira fala do vídeo."}, {"texto": "Essa aqui saiu estranha."}, {"texto": "E a última fala."}]})
    motor = criar_motor(cfg)
    dur = narrar_roteiro(motor, rot, ep / "narracao.wav", 0.1)
    salvar_json(ep / "roteiro_tempos.json", {"duracao": dur, "voz": motor.assinatura, "roteiro": rot.para_dict()})
    (pipe.pasta / "videos").mkdir(parents=True, exist_ok=True)
    (pipe.pasta / "videos" / "01 - Teste.mp4").write_bytes(b"x")
    (ep / "palavras.json").write_text("[]")
    antes = ler_json(ep / "roteiro_tempos.json")["roteiro"]["falas"]
    audio_antes, taxa = sf.read(ep / "narracao.wav", dtype="float32")

    # muda a voz padrão depois: refazer usa a voz com que o vídeo foi narrado
    cfg["narracao"]["velocidade"] = 1.5
    pipe.cfg = cfg
    rot.falas[1].texto = "Essa aqui saiu estranha mas agora ficou bem mais comprida que antes."
    d = ler_json(ep / "roteiro_tempos.json")
    d["roteiro"]["falas"][1]["texto"] = rot.falas[1].texto
    salvar_json(ep / "roteiro_tempos.json", d)
    pipe.refazer_falas(1, [1, 99])
    depois = ler_json(ep / "roteiro_tempos.json")
    f = depois["roteiro"]["falas"]
    audio, _ = sf.read(ep / "narracao.wav", dtype="float32")
    assert depois["voz"] == motor.assinatura and assinatura_cfg(pipe.cfg) == motor.assinatura
    assert abs(depois["duracao"] - len(audio) / taxa) < 0.01
    assert f[0] == antes[0], "a primeira fala não devia mudar"
    a0 = int(round(antes[0]["fim"] * taxa))
    assert np.allclose(audio[:a0], audio_antes[:a0]), "o áudio antes da fala refeita mudou"
    delta = (f[1]["fim"] - f[1]["inicio"]) - (antes[1]["fim"] - antes[1]["inicio"])
    assert delta > 0.5, delta
    assert abs(f[2]["inicio"] - (antes[2]["inicio"] + delta)) < 0.01
    assert not (ep / "palavras.json").exists() and not list((pipe.pasta / "videos").glob("01 - *"))
    try:
        pipe.refazer_falas(1, [])
        raise AssertionError("sem falas devia recusar")
    except RuntimeError:
        pass
    print("OK refazer só uma fala")


def teste_postar(cli: TestClient) -> None:
    import json

    from doomresume import postagem
    saida = TMP / "saida" / "postar_teste"
    (saida / "roteiros").mkdir(parents=True)
    (saida / "videos").mkdir()
    (saida / "plano.json").write_text(json.dumps({"titulo_serie": "Fotossíntese sem sofrimento", "episodios": [
        {"titulo": "A planta é uma usina"}, {"titulo": "Fase clara"}]}), encoding="utf-8")
    for n, t in ((1, "A planta é uma usina"), (2, "Fase clara")):
        (saida / "roteiros" / f"ep{n:02d}.json").write_text(json.dumps({"numero": n, "total": 2, "titulo": t,
            "falas": [{"texto": f"Gancho da parte {n}."}]}), encoding="utf-8")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x568:d=4",
                    "-pix_fmt", "yuv420p", str(saida / "videos" / "01 - A planta e uma usina.mp4")], check=True)
    d = cli.get("/api/projetos/postar_teste/post/1").json()
    assert not d["editada"] and "(Parte 1/2)" in d["texto"] and "Parte 2: Fase clara" in d["texto"], d["texto"]
    assert "#fotossintese" in d["texto"] and "#estudos" in d["texto"] and "#sofrimento" not in d["texto"], d["texto"]
    assert "Fim da série" in postagem.legenda_padrao(saida, 2)
    assert cli.put("/api/projetos/postar_teste/post/1", json={"texto": "Minha legenda #teste"}).status_code == 200
    assert cli.get("/api/projetos/postar_teste/post/1").json()["editada"]
    r = cli.post("/api/projetos/postar_teste/exportar", json={"abrir": False}).json()
    pasta = Path(r["pasta"])
    assert r["videos"] == 1 and (pasta / "01 - A planta e uma usina.mp4").exists()
    assert (pasta / "01 - A planta e uma usina.txt").read_text(encoding="utf-8").strip() == "Minha legenda #teste"
    assert (pasta / "01 - A planta e uma usina.jpg").exists()
    # vazio volta para a sugerida
    cli.put("/api/projetos/postar_teste/post/1", json={"texto": "  "})
    assert not cli.get("/api/projetos/postar_teste/post/1").json()["editada"]
    assert cli.post("/api/projetos/postar_teste/exportar", json={"abrir": False, "episodios": [2]}).status_code == 400
    print("OK postar: legenda e exportação")


def main() -> None:
    try:
        cli = TestClient(criar_app())
        teste_favoritos(cli)
        teste_imagens(cli)
        teste_verificacao(cli)
        teste_biblioteca(cli)
        teste_fila()
        teste_refazer_falas()
        teste_postar(cli)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
