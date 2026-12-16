"""Imagens do próprio material (PDF, PPTX) aparecendo no vídeo.

    python recursos/app/tests/teste_figuras.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import zipfile
from http.server import HTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

import teste_ponta_a_ponta as base  # noqa: E402
from doomresume import figuras  # noqa: E402
from doomresume.config import carregar  # noqa: E402
from doomresume.modelos import Fala, Roteiro  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402
from doomresume.roteirista import ler_json  # noqa: E402

TMP = base.RAIZ / "saida" / "_teste_figuras"


def _png(arq: Path, cor: str, tam: str = "400x300") -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={cor}:s={tam}:d=1",
                    "-frames:v", "1", str(arq)], check=True)


def criar_pdf_com_figuras(arq: Path) -> None:
    """Página 1: texto + foto (azul) com legenda. Página 2: texto + gráfico desenhado em vetor.
    Página 3: um ícone pequeno que NÃO deve virar figura."""
    import pymupdf as fitz
    base.criar_pdf(arq)
    doc = fitz.open(arq)
    azul, icone = TMP / "azul.png", TMP / "icone.png"
    _png(azul, "blue")
    _png(icone, "green", "40x40")
    p = doc.new_page()
    p.insert_textbox(fitz.Rect(50, 40, 550, 120), "Os cloroplastos ficam nas folhas e guardam a clorofila.", fontsize=11)
    p.insert_image(fitz.Rect(100, 140, 500, 440), filename=str(azul))
    p.insert_textbox(fitz.Rect(100, 450, 500, 480), "Figura 1: cloroplastos vistos no microscópio", fontsize=10)
    p = doc.new_page()
    p.insert_textbox(fitz.Rect(50, 40, 550, 100), "Gráfico da produção de glicose no ciclo de Calvin", fontsize=11)
    for i in range(20):  # um gráfico de barras desenhado
        p.draw_rect(fitz.Rect(80 + i * 22, 500 - i * 15, 96 + i * 22, 500), color=(0, 0, 0), fill=(0.9, 0.3, 0.1))
    p.draw_line((70, 500), (540, 500))
    p.draw_line((70, 160), (70, 500))
    p = doc.new_page()
    p.insert_textbox(fitz.Rect(50, 40, 550, 300), "Página com um ícone pequeno. " * 20, fontsize=11)
    p.insert_image(fitz.Rect(500, 700, 520, 720), filename=str(icone))
    doc.saveIncr()
    doc.close()


def teste_extrair_pdf() -> None:
    figs = figuras.extrair(TMP / "fotossintese.pdf", TMP / "so_extrair")
    assert [f["chave"] for f in figs] == ["fig1", "fig2"], figs
    assert figs[0]["pagina"] == 2 and "Figura 1" in figs[0]["contexto"], figs[0]
    assert figs[1]["pagina"] == 3 and figs[1].get("grafico") and "Calvin" in figs[1]["contexto"], figs[1]
    assert figuras.arquivo_da_chave("fig2", TMP / "so_extrair").name == "fig2.png"
    assert figuras.arquivo_da_chave("fig9", TMP / "so_extrair") is None
    assert figuras.arquivo_da_chave("chocado", TMP / "so_extrair") is None
    print("OK figuras do PDF (foto + gráfico em vetor, ícone pequeno de fora)")


def teste_extrair_pptx() -> None:
    pptx = TMP / "aula.pptx"
    _png(TMP / "slide_img.png", "yellow")
    with zipfile.ZipFile(pptx, "w") as z:
        z.writestr("ppt/slides/slide1.xml", '<p:sld xmlns:a="a"><a:p><a:r><a:t>Mitocôndria produz energia</a:t></a:r></a:p></p:sld>')
        z.writestr("ppt/slides/_rels/slide1.xml.rels", '<Relationships><Relationship Target="../media/image1.png"/></Relationships>')
        z.write(TMP / "slide_img.png", "ppt/media/image1.png")
        z.write(TMP / "icone.png", "ppt/media/image2.png")
    figs = figuras.extrair(pptx, TMP / "so_pptx")
    assert len(figs) == 1 and figs[0]["pagina"] == 1 and "Mitocôndria" in figs[0]["contexto"], figs
    print("OK figuras do PowerPoint")


def teste_encaixar() -> None:
    figs = [{"chave": "fig1", "contexto": "cloroplastos clorofila"}, {"chave": "fig2", "contexto": "foguete"},
            {"chave": "fig3", "contexto": "vulcao"}]
    falas = [Fala("Gancho bem forte aqui", "chocado"), Fala("Os cloroplastos têm clorofila"),
             Fala("Outra coisa", "fig9"), Fala("Mais uma"), Fala("E outra"), Fala("Fim", "fig3")]
    n = figuras.encaixar(falas, figs)
    chaves = [f.imagem for f in falas]
    assert n == 3 and chaves[1] == "fig1" and chaves.count("fig2") == 1 and chaves[5] == "fig3", chaves
    assert chaves[0] == "chocado" and "fig9" not in chaves, chaves
    plano = {"episodios": [{"titulo": "Luz", "pontos": ["cloroplastos e clorofila"]},
                           {"titulo": "Vulcões", "pontos": ["vulcao explode"]}]}
    g = figuras.dividir_por_episodio(figs, plano)
    assert g[0][0]["chave"] == "fig1" and "fig3" in [f["chave"] for f in g[1]], g
    print("OK figuras encaixadas nas falas e divididas pelos episódios")


def teste_video() -> None:
    srv = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = carregar(sobrescrever={
        "saida": str(TMP / "saida"),
        "modo": "unico",
        "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}", "quiz": False},
        "narracao": {"motor": "espeak"},
        "legendas": {"alinhamento": "proporcional"},
        "fundo": {"pasta": str(TMP / "assets" / "gameplay")},
        "imagens": {"pasta": str(TMP / "assets" / "imagens")},
        "musica": {"pasta": str(TMP / "assets" / "musica")},
        "video": {"encoder": "libx264"},
    })
    base.OllamaFalso.recebidos.clear()
    saidas = Pipeline(cfg, TMP / "fotossintese.pdf").rodar()
    srv.shutdown()
    assert len(saidas) == 1, saidas
    pasta = TMP / "saida" / "fotossintese"
    pedido = next(c for c in base.OllamaFalso.recebidos if "ganchos_extras" in c["format"]["properties"])
    assert "IMAGENS DO MATERIAL" in pedido["messages"][1]["content"] and "fig2" in pedido["messages"][1]["content"]
    rot = Roteiro.de_dict(ler_json(pasta / "roteiros" / "ep01.json"))
    com = [f for f in rot.falas if figuras.chave_de_figura(f.imagem)]
    assert {f.imagem for f in com} == {"fig1", "fig2"}, [f.imagem for f in rot.falas]

    # no meio da fala com a fig1 (azul) o centro da imagem tem que ser azul
    tempos = ler_json(pasta / "ep01" / "roteiro_tempos.json")
    falas_t = tempos["roteiro"]["falas"]
    i = next(k for k, f in enumerate(rot.falas) if f.imagem == "fig1")
    t = falas_t[i]["inicio"] + 0.8
    quadro = TMP / "quadro.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(saidas[0]), "-frames:v", "1",
                    "-vf", f"crop=40:40:520:{int(1920 * 0.36) - 20},scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24",
                    str(quadro)], check=True)
    r, g, b = quadro.read_bytes()[:3]
    assert b > 150 and r < 80 and g < 80, (r, g, b)
    print("OK figuras do PDF no roteiro e no vídeo")


def teste_servidor() -> None:
    os.environ["DOOMRESUME_CONFIG"] = str(TMP / "config.yaml")
    (TMP / "config.yaml").write_text(f"saida: {TMP / 'saida'}\n", encoding="utf-8")
    from fastapi.testclient import TestClient
    from doomresume.gui import servidor
    servidor.PREFERENCIAS = TMP / "interface.json"
    cli = TestClient(servidor.criar_app())
    lista = cli.get("/api/projetos/fotossintese/figuras").json()
    assert [f["chave"] for f in lista] == ["fig1", "fig2"], lista
    assert cli.get(lista[0]["url"]).status_code == 200
    assert cli.get("/api/projetos/fotossintese/figuras/..%2Ffotossintese.pdf").status_code == 404
    achadas = cli.post("/api/imagens/achar", json={"chaves": ["fig1", "fig7"], "projeto": "fotossintese"}).json()
    assert achadas["fig1"] == [lista[0]["url"]] and achadas["fig7"] == [], achadas
    print("OK aba Imagens mostra as figuras do material")


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    base.preparar_assets(TMP / "assets")
    criar_pdf_com_figuras(TMP / "fotossintese.pdf")
    teste_extrair_pdf()
    teste_extrair_pptx()
    teste_encaixar()
    teste_video()
    teste_servidor()
    shutil.rmtree(TMP, ignore_errors=True)
    print("\nTudo certo com as figuras do material.")


if __name__ == "__main__":
    main()
