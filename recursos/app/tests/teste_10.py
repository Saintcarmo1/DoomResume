"""Teste decisivo da 1.0, simulado: com o servidor de verdade num processo separado, põe na fila um
PDF, um PowerPoint e fotos do caderno com diálogo e quiz; mata o processo no meio (como fechar o
app ou desligar o PC), abre de novo, clica em "Continuar de onde parou" e confere que tudo termina
sem erro, sem vídeo pela metade.

    python recursos/app/tests/teste_10.py      (uns 3 minutos; precisa de FFmpeg e espeak-ng)
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import zipfile
from http.server import HTTPServer
from pathlib import Path

import requests

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

import teste_etapa3 as e3  # noqa: E402
import teste_ponta_a_ponta as base  # noqa: E402

TMP = base.RAIZ / "saida" / "_teste_10"


def porta() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def subir_servidor(p: int, cfg: Path) -> subprocess.Popen:
    env = {**os.environ, "DOOMRESUME_CONFIG": str(cfg), "PYTHONUNBUFFERED": "1"}
    codigo = ("import uvicorn; from doomresume.gui.servidor import criar_app; "
              f"uvicorn.run(criar_app(), host='127.0.0.1', port={p}, log_level='warning')")
    proc = subprocess.Popen([sys.executable, "-c", codigo], cwd=APP, env=env,
                            stdout=open(TMP / f"servidor_{p}.log", "w"), stderr=subprocess.STDOUT,  # noqa: SIM115
                            start_new_session=True)
    for _ in range(100):
        try:
            requests.get(f"http://127.0.0.1:{p}/api/trabalho", timeout=1)
            return proc
        except requests.RequestException:
            time.sleep(0.2)
    raise RuntimeError("servidor não subiu")


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    base.preparar_assets(TMP / "assets")
    base.RESPOSTAS["falas"] = e3.DIALOGO
    ollama = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    threading.Thread(target=ollama.serve_forever, daemon=True).start()
    import yaml
    cfg = TMP / "c.yaml"
    cfg.write_text(yaml.safe_dump({
        "saida": str(TMP / "saida"),
        "roteiro": {"url": f"http://127.0.0.1:{ollama.server_port}", "caracteres_por_video": 200},
        "narracao": {"motor": "espeak", "pausa_quiz": 1.0}, "legendas": {"alinhamento": "proporcional"},
        "fundo": {"pasta": str(TMP / "assets" / "gameplay")}, "imagens": {"pasta": str(TMP / "assets" / "imagens")},
        "musica": {"pasta": str(TMP / "assets" / "musica")}, "video": {"encoder": "libx264"},
        "avisos": {"notificacao": False},
    }), encoding="utf-8")

    # materiais: PDF, PowerPoint e 2 fotos do caderno
    pdf = TMP / "fotossintese.pdf"
    base.criar_pdf(pdf)
    pptx = TMP / "aula.pptx"
    slide = '<p:sld xmlns:a="a" xmlns:p="p"><a:p><a:r><a:t>{}</a:t></a:r></a:p></p:sld>'
    with zipfile.ZipFile(pptx, "w") as z:
        z.writestr("ppt/slides/slide1.xml", slide.format("Fotossíntese: a planta transforma luz em energia química "
                                                         "nos cloroplastos, usando água e gás carbônico. " * 4))
    foto = TMP / "pagina.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=200x300:d=1",
                    "-frames:v", "1", str(foto)], check=True)

    p1 = porta()
    srv = subir_servidor(p1, cfg)
    url = f"http://127.0.0.1:{p1}"
    nomes = []
    try:
        for arq in (pdf, pptx):
            nomes.append(requests.post(f"{url}/api/material", data=arq.read_bytes(), headers={"X-Nome": arq.name}).json()["nome"])
        r = requests.post(f"{url}/api/material", data=foto.read_bytes(), headers={"X-Nome": "caderno 1.jpg"}).json()
        requests.post(f"{url}/api/material", data=foto.read_bytes(), headers={"X-Nome": "caderno 2.jpg", "X-Juntar": r["nome"]})
        nomes.append(r["nome"])
        opcoes = {"formato": "dialogo", "quiz": True}
        for n in nomes:
            assert requests.post(f"{url}/api/gerar", json={"projeto": n, "opcoes": opcoes, "fila": True}).status_code == 200
        t = requests.get(f"{url}/api/trabalho").json()
        assert t["projeto"] == nomes[0] and [f["projeto"] for f in t["fila"]] == nomes[1:], t

        # espera o primeiro chegar na montagem do vídeo e "desliga o PC"
        for _ in range(600):
            t = requests.get(f"{url}/api/trabalho").json()
            if any(linha["msg"].startswith("Montando vídeo") for linha in t["linhas"]):
                break
            assert t["estado"] != "erro", t["erro"]
            time.sleep(0.2)
        else:
            raise AssertionError("não chegou na montagem")
        time.sleep(1.5)
    finally:
        os.killpg(srv.pid, signal.SIGKILL)
        srv.wait()
    print("  processo morto no meio da montagem do vídeo 1 de", nomes[0])

    # reabre: aparece como interrompido e continua
    p2 = porta()
    srv = subir_servidor(p2, cfg)
    url = f"http://127.0.0.1:{p2}"
    try:
        t = requests.get(f"{url}/api/trabalho").json()
        assert [i["projeto"] for i in t["interrompidos"]] == nomes, t["interrompidos"]
        r = requests.post(f"{url}/api/interrompidos/continuar").json()
        assert r["retomados"] == 3 and not r["erros"], r
        inicio = time.time()
        while True:
            t = requests.get(f"{url}/api/trabalho").json()
            if t["estado"] == "erro":
                raise AssertionError(t["erro"])
            if t["estado"] != "rodando" and not t["fila"]:
                break
            assert time.time() - inicio < 600, "demorou demais"
            time.sleep(0.5)
        hist = [h for h in t["historico"] if h["tipo"] == "videos"]
        assert len(hist) >= 3 and all(h["estado"] == "pronto" for h in hist[:3]), hist
    finally:
        os.killpg(srv.pid, signal.SIGKILL)
        srv.wait()
        ollama.shutdown()

    for n in nomes:
        pasta = TMP / "saida" / n
        videos = sorted((pasta / "videos").glob("*.mp4"))
        plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
        assert len(videos) == len(plano["episodios"]), (n, videos)
        assert not list(pasta.rglob("*.parcial")) and not list(pasta.rglob("*.tmp")), n
        rot = json.loads((pasta / "ep01" / "roteiro_tempos.json").read_text(encoding="utf-8"))
        assert "|b:" in rot["voz"] and any(f.get("tipo") == "quiz_pergunta" for f in rot["roteiro"]["falas"]), n
        for v in videos:
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                        str(v)], capture_output=True, text=True).stdout)
            assert dur > 5, (v, dur)
    assert not (TMP / "saida" / ".trabalhos.json").exists()
    print(f"OK teste decisivo: {', '.join(nomes)} terminaram depois de fechar no meio e continuar")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
