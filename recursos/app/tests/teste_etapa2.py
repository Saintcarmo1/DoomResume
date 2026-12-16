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

import yaml

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

TMP = Path(tempfile.mkdtemp(prefix="doomresume_etapa2_"))
(TMP / "imagens").mkdir()
(TMP / "c.yaml").write_text(yaml.safe_dump({"saida": str(TMP / "saida"), "imagens": {"pasta": str(TMP / "imagens")},
                                            "narracao": {"motor": "espeak"}}), encoding="utf-8")
os.environ["DOOMRESUME_CONFIG"] = str(TMP / "c.yaml")

from fastapi.testclient import TestClient  # noqa: E402

from doomresume import favoritos as F  # noqa: E402
from doomresume.gui.servidor import criar_app  # noqa: E402
from doomresume.roteirista import _sistema  # noqa: E402

# nada de mexer no recursos/ de verdade
F.ESTILOS_MEUS = TMP / "estilos"
F.ARQ_FAVORITOS = TMP / "favoritos.json"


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


def main() -> None:
    try:
        cli = TestClient(criar_app())
        teste_favoritos(cli)
        teste_imagens(cli)
        teste_verificacao(cli)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
