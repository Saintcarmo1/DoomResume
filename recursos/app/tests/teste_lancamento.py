"""Relatar um problema (.zip com registros, sem dados pessoais) e o aviso de responsabilidade."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doomresume import relatorio as R

RAIZ = Path(__file__).resolve().parent.parent.parent.parent


def main():
    tmp = Path(tempfile.mkdtemp())
    rec = tmp / "recursos"
    rec.mkdir()
    (rec / "interface.log").write_text("erro em C:\\Users\\FulanoTeste\\doom\\x.py\nTraceback...\n", encoding="utf-8")
    (rec / "config.yaml").write_text("roteiro:\n  modelo: gemma4:12b\n", encoding="utf-8")
    (rec / "instalador.log").write_bytes(b"x" * (R.LIMITE + 5000))
    with mock.patch.object(R, "RECURSOS", rec), mock.patch.dict(os.environ, {"USERNAME": "FulanoTeste"}):
        arq = R.criar(tmp / "saida", {"verificar_o_pc.json": {"itens": [{"id": "ffmpeg", "estado": "ok"}]}},
                      "Travou na narração")
    with zipfile.ZipFile(arq) as z:
        nomes = set(z.namelist())
        assert {"sistema.txt", "interface.log", "config.yaml", "instalador.log", "verificar_o_pc.json",
                "o_que_aconteceu.txt"} <= nomes, nomes
        log = z.read("interface.log").decode()
        assert "FulanoTeste" not in log and "<usuario>" in log
        assert len(z.read("instalador.log")) < R.LIMITE + 100  # só o fim dos registros grandes
        assert json.loads(z.read("verificar_o_pc.json"))["itens"][0]["id"] == "ffmpeg"
        assert "DoomResume" in z.read("sistema.txt").decode()
        assert not any(n.endswith((".mp4", ".wav")) for n in nomes)

    # pelo servidor: cria em saida/relatorios e devolve o nome
    from fastapi.testclient import TestClient

    import doomresume.gui.servidor as S
    with mock.patch.object(S, "abrir_no_explorer", lambda *_: None), \
            mock.patch.object(S, "pasta_saida", lambda: tmp / "saida2"):
        cli = TestClient(S.criar_app())
        r = cli.post("/api/relatorio", json={"descricao": "teste"})
        assert r.status_code == 200, r.text
        assert (tmp / "saida2" / "_relatorios" / r.json()["nome"]).exists()
        assert cli.post("/api/abrir-link", json={"url": "https://exemplo.com"}).status_code == 400

    lic = (RAIZ / "LICENSE").read_text(encoding="utf-8")
    assert "Caio" in lic and "AVISO DE RESPONSABILIDADE" in lic
    html = (RAIZ / "recursos" / "app" / "doomresume" / "gui" / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="relatar"' in html and "aviso-direitos" in html
    print("OK relatar um problema e aviso de responsabilidade")


if __name__ == "__main__":
    main()
