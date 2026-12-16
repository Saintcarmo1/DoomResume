"""Teste de ponta a ponta sem GPU e sem baixar modelos.

Simula o Ollama com um servidor falso, usa espeak-ng como voz, alinhamento proporcional
e um "gameplay" sintético do ffmpeg. Serve para conferir que o encanamento está certo.

  python recursos/app/tests/teste_ponta_a_ponta.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent  # recursos/app
RAIZ = APP.parent.parent  # pasta do DoomResume.exe
sys.path.insert(0, str(APP))

from doomresume.config import carregar  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402

TMP = RAIZ / "saida" / "_teste"

RESPOSTAS = {
    "topicos": {"topicos": [
        {"titulo": "Fotossíntese", "pontos": ["Plantas transformam luz em energia química",
                                              "Ocorre nos cloroplastos com clorofila",
                                              "Usa gás carbônico e água e libera oxigênio"]},
        {"titulo": "Fases", "pontos": ["Fase clara produz ATP", "Ciclo de Calvin fixa carbono"]}]},
    "episodios": {"titulo_serie": "Fotossíntese sem sofrimento", "episodios": [
        {"titulo": "A planta é uma usina", "pontos": ["luz vira energia química", "cloroplastos"]},
        {"titulo": "Fase clara e Calvin", "pontos": ["fase clara produz ATP", "ciclo de Calvin"]}]},
    "falas": {"titulo": "A planta é uma usina", "falas": [
        {"texto": "Mano, sua planta de vaso é literalmente uma usina solar.", "imagem": "chocado"},
        {"texto": "Ela pega a luz do sol e transforma em comida.", "imagem": ""},
        {"texto": "Isso acontece dentro dos cloroplastos, que são tipo painéis solares verdes.", "imagem": ""},
        {"texto": "Ela puxa gás carbônico do ar e água da raiz.", "imagem": "planta"},
        {"texto": "E ainda devolve oxigênio de brinde pra você respirar.", "imagem": ""},
        {"texto": "Na parte dois eu te conto como essa fábrica funciona por dentro.", "imagem": ""}]},
}


class OllamaFalso(BaseHTTPRequestHandler):
    recebidos: list = []  # corpos dos pedidos, para os testes conferirem os prompts

    def log_message(self, *a):
        pass

    def _json(self, dados):
        corpo = json.dumps(dados).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        self._json({"models": [{"name": "qwen3:14b"}, {"name": "gemma4:12b"}]})

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        OllamaFalso.recebidos.append(corpo)
        if self.path == "/api/generate":
            return self._json({})
        if "format" not in corpo:  # leitura de foto (modelo de visão): devolve o texto "lido"
            return self._json({"message": {"content": "Anotações do caderno: a fotossíntese acontece nos "
                               "cloroplastos, usa luz, água e gás carbônico e libera oxigênio. " * 3}})
        chave = next(iter(corpo["format"]["properties"]))
        chave = "episodios" if chave == "titulo_serie" else ("falas" if chave == "titulo" else chave)
        self._json({"message": {"content": json.dumps(RESPOSTAS[chave], ensure_ascii=False)}})


def preparar_assets(pasta: Path) -> None:
    (pasta / "gameplay").mkdir(parents=True, exist_ok=True)
    (pasta / "imagens").mkdir(exist_ok=True)
    (pasta / "musica").mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=40",
                    "-c:v", "libx264", "-preset", "ultrafast", str(pasta / "gameplay" / "teste.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=400x400:d=1",
                    "-frames:v", "1", str(pasta / "imagens" / "chocado.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=20",
                    str(pasta / "musica" / "bip.wav")], check=True)


def criar_pdf(arq: Path) -> None:
    import pymupdf as fitz
    doc = fitz.open()
    pagina = doc.new_page()
    texto = ("Fotossíntese\n\nA fotossíntese é o processo pelo qual plantas, algas e algumas bactérias "
             "transformam energia luminosa em energia química. Ocorre nos cloroplastos, organelas que "
             "contêm clorofila. A planta absorve gás carbônico e água e libera oxigênio.\n\n"
             "A fase clara ocorre nos tilacoides e produz ATP e NADPH. O ciclo de Calvin ocorre no "
             "estroma e fixa o carbono, produzindo glicose. ") * 2
    pagina.insert_textbox(fitz.Rect(50, 50, 550, 800), texto, fontsize=11)
    doc.save(arq)


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    preparar_assets(TMP / "assets")
    pdf = TMP / "fotossintese.pdf"
    criar_pdf(pdf)

    srv = HTTPServer(("127.0.0.1", 0), OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    cfg = carregar(sobrescrever={
        "saida": str(TMP / "saida"),
        "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}", "caracteres_por_video": 200},  # material de teste é curtinho
        "narracao": {"motor": "espeak"},
        "legendas": {"alinhamento": "proporcional"},
        "fundo": {"pasta": str(TMP / "assets" / "gameplay")},
        "imagens": {"pasta": str(TMP / "assets" / "imagens")},
        "musica": {"pasta": str(TMP / "assets" / "musica")},
        "video": {"encoder": "libx264"},
    })
    saidas = Pipeline(cfg, pdf).rodar()
    assert len(saidas) == 2, saidas
    for s in saidas:
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(s)],
                                         capture_output=True, text=True, check=True).stdout)
        v = next(x for x in info["streams"] if x["codec_type"] == "video")
        assert (v["width"], v["height"]) == (1080, 1920), v
        assert any(x["codec_type"] == "audio" for x in info["streams"])
        print("OK", s.name, f"{float(v['duration']):.1f}s")
    srv.shutdown()


if __name__ == "__main__":
    main()
