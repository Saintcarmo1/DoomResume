"""Teste completo no PC de quem usa: confere, de verdade, cada peça do DoomResume.

Roda pela interface (Verificar o PC > Teste completo) ou no Prompt de Comando, na pasta recursos\\app:
    python -m doomresume.autoteste            (tudo, uns 5 a 15 minutos)
    python -m doomresume.autoteste --rapido   (sem o vídeo de ponta a ponta)

Cada etapa diz OK, AVISO ou ERRO com o que fazer. O resumo fica em recursos/autoteste.log e o vídeo
de teste em saida/autoteste-doomresume/ (pode apagar pelos Recentes depois de assistir).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from .config import RECURSOS, caminho, carregar

MATERIAL = """Fotossíntese

A fotossíntese é o processo em que plantas, algas e algumas bactérias transformam a energia da luz em
energia química. Ela acontece principalmente nas folhas, dentro dos cloroplastos, organelas que têm um
pigmento verde chamado clorofila. A clorofila absorve sobretudo a luz azul e a vermelha e reflete a verde,
por isso as folhas parecem verdes.

A planta usa gás carbônico do ar, que entra pelos estômatos, e água, que vem do solo pelas raízes.
Com a energia da luz, ela produz glicose, um açúcar que serve de alimento, e libera oxigênio.
A equação resumida é: 6 CO2 + 6 H2O + luz -> C6H12O6 + 6 O2.

O processo tem duas fases. Na fase clara, que depende diretamente da luz e acontece nos tilacoides,
a água é quebrada (fotólise), o oxigênio é liberado e a célula produz ATP e NADPH. Na fase escura,
também chamada de ciclo de Calvin, que acontece no estroma, o ATP e o NADPH são usados para fixar o
gás carbônico e montar a glicose.

A fotossíntese é a base de quase todas as cadeias alimentares e é a principal fonte do oxigênio que
respiramos. Fatores como intensidade de luz, concentração de gás carbônico e temperatura mudam a
velocidade do processo.
"""
FRASE_VOZ = "A fotossíntese transforma a luz do sol em alimento para a planta."


class Resultado:
    def __init__(self, nome: str):
        self.nome, self.estado, self.detalhe, self.segundos = nome, "rodando", "", 0.0

    def dict(self) -> dict:
        return {"nome": self.nome, "estado": self.estado, "detalhe": self.detalhe, "segundos": round(self.segundos, 1)}


class Autoteste:
    def __init__(self, cfg=None, log=print, rapido: bool = False, cancelar=None, pasta: Path | None = None):
        self.cfg = cfg or carregar()
        self.log = log
        self.rapido = rapido
        self.cancelar = cancelar or (lambda: False)
        self.pasta = pasta or RECURSOS / "autoteste"
        self.resultados: list[Resultado] = []
        self.audio: Path | None = None

    # ------------------------------------------------------------------
    def etapa(self, nome: str, funcao) -> Resultado:
        if self.cancelar():
            raise KeyboardInterrupt
        r = Resultado(nome)
        self.resultados.append(r)
        self.log(f"▶ {nome}...")
        t = time.time()
        try:
            detalhe = funcao()
            r.estado, r.detalhe = ("aviso", detalhe[1]) if isinstance(detalhe, tuple) else ("ok", detalhe or "")
        except Exception as e:
            from .erros import explicar
            r.estado, r.detalhe = "erro", explicar(e)
        r.segundos = time.time() - t
        marca = {"ok": "OK", "aviso": "AVISO", "erro": "ERRO"}[r.estado]
        self.log(f"  {marca} ({r.segundos:.0f}s) {r.detalhe}".rstrip())
        return r

    def rodar(self) -> list[dict]:
        self.pasta.mkdir(parents=True, exist_ok=True)
        inicio = time.time()
        self.etapa("Pastas com permissão de escrita", self.permissoes)
        self.etapa("Placa de vídeo e perfil de modelos", self.placa)
        self.etapa("FFmpeg (montagem de vídeo)", self.ffmpeg)
        ollama = self.etapa("Ollama e modelo de IA", self.ollama)
        self.etapa("Ler PDF, Word, PowerPoint e TXT", self.leitura)
        if ollama.estado == "ok":
            self.etapa("Ler foto do caderno (visão)", self.foto)
        voz = self.etapa("Voz (narrar uma frase)", self.voz)
        if voz.estado != "erro":
            self.etapa("Legendas (Whisper)", self.whisper)
        if not self.rapido and ollama.estado == "ok":
            self.etapa("Vídeo completo: diálogo, quiz e legendas", self.video)
        total = time.time() - inicio
        self.salvar(total)
        erros = sum(r.estado == "erro" for r in self.resultados)
        avisos = sum(r.estado == "aviso" for r in self.resultados)
        self.log(f"Teste completo em {total / 60:.1f} min: {len(self.resultados) - erros - avisos} OK, "
                 f"{avisos} aviso(s), {erros} erro(s). Resumo em recursos\\autoteste.log")
        if erros:
            raise RuntimeError(f"{erros} etapa(s) do teste deram erro. Veja o registro acima ou recursos\\autoteste.log.")
        return [r.dict() for r in self.resultados]

    def salvar(self, total: float) -> None:
        from . import __version__
        titulo = f"DoomResume {__version__} - teste completo em {time.strftime('%d/%m/%Y %H:%M')} ({total / 60:.1f} min)"
        linhas = [titulo, ""]
        for r in self.resultados:
            linhas.append(f"[{r.estado.upper():5}] {r.nome} ({r.segundos:.0f}s) {r.detalhe}".rstrip())
        try:
            (self.pasta.parent / "autoteste.log").write_text("\n".join(linhas) + "\n", encoding="utf-8")
        except OSError:
            pass

    # ------------------------------------------------------------------ etapas
    def permissoes(self):
        from .erros import pastas_sem_permissao
        ruins = pastas_sem_permissao([RECURSOS, caminho(self.cfg.saida)])
        if ruins:
            raise PermissionError(f"Sem permissão para gravar em {ruins[0]}")
        return "recursos e saida gravam normalmente."

    def placa(self):
        from .desempenho import PLACAS, vram_total_gb
        gb = vram_total_gb()
        pa = self.cfg.desempenho.get("placa_aplicada", 12)
        nome = PLACAS[pa]["nome"] if pa in PLACAS else "personalizado"
        texto = f"modo {nome}: texto {self.cfg.roteiro.modelo}, voz {self.cfg.narracao.qwen_modelo.split('/')[-1]}"
        if gb is None:
            return ("aviso", "Nenhuma placa NVIDIA encontrada: funciona, mas bem mais devagar. " + texto)
        return f"{gb:.0f} GB, {texto}."

    def ffmpeg(self):
        if not shutil.which("ffmpeg"):
            raise FileNotFoundError("ffmpeg")
        saida = self.pasta / "teste_ffmpeg.mp4"
        base = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=2"]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(base + ["-c:v", "h264_nvenc", str(saida)], capture_output=True, text=True, creationflags=flags)
        if r.returncode == 0:
            return "codifica na placa de vídeo (NVENC)."
        r = subprocess.run(base + ["-c:v", "libx264", "-preset", "veryfast", str(saida)],
                           capture_output=True, text=True, creationflags=flags)
        if r.returncode != 0:
            raise RuntimeError(f"FFmpeg falhou: {r.stderr.strip()[:200]}")
        return ("aviso", "NVENC indisponível: usa o processador (libx264), mais lento.")

    def ollama(self):
        import requests

        from .llm import Ollama
        r = self.cfg.roteiro
        url = str(r.get("url") or "http://localhost:11434").rstrip("/")
        cliente = Ollama(url, r.modelo, 0.2, 4096)
        cliente.verificar()
        corpo = {"model": r.modelo, "stream": False, "think": False, "options": {"num_predict": 20},
                 "messages": [{"role": "user", "content": "Responda só com a palavra: pronto"}]}
        t = time.time()
        resp = requests.post(f"{url}/api/chat", json=corpo, timeout=600)
        if resp.status_code == 400 and "think" in resp.text.lower():
            corpo.pop("think")
            resp = requests.post(f"{url}/api/chat", json=corpo, timeout=600)
        resp.raise_for_status()
        resposta = resp.json()["message"]["content"].strip()
        if not resposta:
            raise RuntimeError(f"O modelo {r.modelo} respondeu vazio.")
        return f"{r.modelo} respondeu em {time.time() - t:.0f}s (inclui carregar)."

    def leitura(self):
        from .leitura import extrair_texto
        feitos = []
        txt = self.pasta / "material.txt"
        txt.write_text(MATERIAL, encoding="utf-8")
        feitos.append(("TXT", txt))
        try:
            import pymupdf as fitz
            pdf = self.pasta / "material.pdf"
            with fitz.open() as doc:
                pagina = doc.new_page()
                pagina.insert_textbox(pagina.rect + (40, 40, -40, -40), MATERIAL, fontsize=10)
                doc.save(pdf)
            feitos.append(("PDF", pdf))
        except ImportError:
            pass
        from html import escape
        paragrafos = [p for p in MATERIAL.split("\n\n") if p.strip()]
        docx = self.pasta / "material.docx"
        with zipfile.ZipFile(docx, "w") as z:
            corpo = "".join(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>" for p in paragrafos)
            z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{corpo}</w:body></w:document>')
        feitos.append(("Word", docx))
        pptx = self.pasta / "material.pptx"
        with zipfile.ZipFile(pptx, "w") as z:
            for i, p in enumerate(paragrafos, 1):
                z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld><a:p><a:r><a:t>{escape(p)}</a:t></a:r></a:p></p:sld>")
        feitos.append(("PowerPoint", pptx))
        ok = []
        for nome, arq in feitos:
            texto = extrair_texto(arq, self.cfg, log=lambda *_: None)
            if "clorofila" not in texto.lower():
                raise RuntimeError(f"O texto do {nome} saiu errado.")
            ok.append(nome)
        return ", ".join(ok) + " lidos."

    def foto(self):
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            return ("aviso", "Pillow não instalado: não deu para criar a foto de teste (o resto funciona).")
        from .config import APP
        from .leitura import extrair_texto
        pasta = self.pasta / "fotos"
        shutil.rmtree(pasta, ignore_errors=True)
        pasta.mkdir(parents=True)
        img = Image.new("RGB", (1200, 700), "white")
        d = ImageDraw.Draw(img)
        try:
            fonte = ImageFont.truetype(str(APP / "fontes" / "Anton-Regular.ttf"), 64)
        except OSError:
            fonte = ImageFont.load_default()
        for i, linha in enumerate(["FOTOSSINTESE", "luz + agua + CO2", "glicose + oxigenio", "clorofila"]):
            d.text((60, 60 + i * 140), linha, fill="black", font=fonte)
        img.save(pasta / "caderno.png")
        lista = self.pasta / "caderno.fotos"
        lista.write_text("caderno.png\n", encoding="utf-8")
        texto = ""
        try:
            texto = extrair_texto(lista, self.cfg, log=lambda *_: None)
        except ValueError as e:
            if "Quase nenhum texto" not in str(e):
                raise
            texto = (pasta / "caderno.png.txt").read_text(encoding="utf-8")
        achou = sum(p in texto.lower() for p in ("fotoss", "glicose", "clorofila", "oxig"))
        if achou < 2:
            raise RuntimeError(f"O modelo não leu a foto direito (leu: {texto[:80]!r}).")
        return f"{achou} de 4 palavras lidas com {self.cfg.roteiro.get('modelo_visao') or self.cfg.roteiro.modelo}."

    def voz(self):
        import numpy as np
        import soundfile as sf

        from .desempenho import garantir_vram, vram_voz
        from .tts import criar_motor
        from .vozes import liberar_llm
        cfg = self.cfg
        try:
            liberar_llm(cfg)
        except Exception:
            pass
        if cfg.narracao.motor == "qwen":
            garantir_vram(cfg, vram_voz(cfg), "a voz", self.log)
        motores = []
        motor = criar_motor(cfg, lambda m: motores.append(m))
        t = time.time()
        audio = np.asarray(motor.falar(FRASE_VOZ), dtype=np.float32)
        seg = len(audio) / motor.taxa
        if seg < 1:
            raise RuntimeError("A voz saiu vazia.")
        self.audio = self.pasta / "voz.wav"
        sf.write(self.audio, audio, motor.taxa)
        nome = type(motor).__name__
        del motor
        try:
            from .tts.qwen_tts import _liberar_gpu
            _liberar_gpu()
        except ImportError:
            pass
        detalhe = f"{nome}, {seg:.1f}s de áudio em {time.time() - t:.0f}s (ouça em recursos\\autoteste\\voz.wav)."
        reserva = [m for m in motores if "reserva" in m.lower() or "kokoro" in m.lower()]
        if cfg.narracao.motor == "qwen" and "Qwen" not in nome:
            return ("aviso", f"Usou a voz reserva: {(reserva or motores or [''])[0][:160]}")
        return detalhe

    def whisper(self):
        from .alinhamento import transcrever
        if not self.audio:
            raise RuntimeError("Sem áudio da etapa anterior.")
        lg = self.cfg.legendas
        texto = transcrever(self.audio, lg.whisper_modelo, lg.get("dispositivo", "cpu"), "pt")
        alvo = {"fotossintese", "fotossíntese", "luz", "sol", "alimento", "planta"}
        achou = sum(p.strip(".,!?").lower() in alvo for p in texto.split())
        if achou < 2:
            return ("aviso", f"Transcreveu, mas diferente do esperado: {texto[:80]!r}")
        return f"{lg.whisper_modelo} ouviu: {texto[:70]!r}"

    def video(self):
        from .pipeline import Pipeline
        material = self.pasta / "Autoteste DoomResume.txt"
        material.write_text(MATERIAL, encoding="utf-8")
        cfg = self.cfg
        cfg["roteiro"].update({"modo": "serie", "episodios": 1, "formato": "dialogo", "quiz": True})
        p = Pipeline(cfg, material, refazer="tudo")
        p.log = lambda msg: self.log(f"    {msg}")
        saidas = p.rodar()
        if not saidas or not saidas[0].exists():
            raise RuntimeError("O vídeo não foi criado.")
        rot = json.loads(next((p.pasta / "roteiros").glob("ep*.json")).read_text(encoding="utf-8"))
        falas = rot.get("falas", [])
        dialogo = any(f.get("quem") == "b" for f in falas)
        quiz = bool(rot.get("quiz"))
        mb = saidas[0].stat().st_size / 1024 ** 2
        faltou = [n for n, ok in (("diálogo", dialogo), ("quiz", quiz)) if not ok]
        texto = f"{saidas[0].name} ({mb:.1f} MB) em {p.pasta}"
        if faltou:
            return ("aviso", f"Vídeo criado, mas sem {' e '.join(faltou)}: {texto}")
        return texto


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Teste completo do DoomResume neste PC.")
    ap.add_argument("--rapido", action="store_true", help="pula o vídeo de ponta a ponta")
    a = ap.parse_args()
    try:
        Autoteste(rapido=a.rapido, log=lambda m: print(m, flush=True)).rodar()
    except RuntimeError as e:
        print(e)
        sys.exit(1)


if __name__ == "__main__":
    main()
