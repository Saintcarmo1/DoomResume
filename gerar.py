"""DoomResume: transforma um PDF de estudo em vídeos curtos estilo doomscrolling.

Exemplos:
  python gerar.py apostila.pdf
  python gerar.py apostila.pdf --modo unico
  python gerar.py apostila.pdf --episodios 5 --estilo fofoca --voz pf_dora
  python gerar.py apostila.pdf --so-roteiro        (escreve os roteiros para você revisar)
  python gerar.py apostila.pdf --refazer video     (refaz só a montagem, ex. com outro gameplay)
  python gerar.py apostila.pdf --perfil tsundere   (personalidade do narrador; lista: python perfis.py)
  python gerar.py apostila.pdf --instrucoes "termine chamando para a parte 2"
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Guarda os modelos baixados (voz Kokoro, Whisper) dentro da pasta do projeto,
# e não em C:\Users\...\.cache. Assim tudo fica no mesmo disco do código.
os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent / "modelos" / "huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # aviso inofensivo no Windows

from doomresume.config import carregar  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera vídeos estilo doomscrolling a partir de material de estudo.")
    ap.add_argument("material", type=Path, help="PDF, TXT, MD ou DOCX")
    ap.add_argument("--config", type=Path, help="outro arquivo de configuração (opcional)")
    ap.add_argument("--modo", choices=["serie", "unico"], help="série de vídeos curtos ou um vídeo só")
    ap.add_argument("--episodios", help="quantos vídeos na série (número ou 'auto')")
    ap.add_argument("--estilo", help="brainrot, fofoca, professor_maluco (prompts/estilos/)")
    ap.add_argument("--modelo", help="modelo do Ollama, ex. qwen3:14b")
    ap.add_argument("--voz", help="voz do banco (python criar_vozes.py --listar) ou do Kokoro")
    ap.add_argument("--perfil", help="personalidade do narrador (python perfis.py para ver a lista)")
    ap.add_argument("--emocao", help="como a voz deve soar, ex. 'grumpy, muttering'")
    ap.add_argument("--instrucoes", help="pedidos livres para o roteiro, entre aspas")
    ap.add_argument("--velocidade", type=float, help="velocidade da fala, ex. 1.15")
    ap.add_argument("--narracao", choices=["qwen", "kokoro", "piper", "espeak"], help="motor de voz")
    ap.add_argument("--alinhamento", choices=["whisper", "proporcional"], help="como sincronizar legendas")
    ap.add_argument("--so-roteiro", action="store_true", help="para depois de escrever os roteiros")
    ap.add_argument("--so", help="só estes episódios, ex. 1,3,5")
    ap.add_argument("--refazer", choices=["tudo", "roteiro", "narracao", "video"],
                    help="refaz a partir desta etapa em vez de reaproveitar o que já existe")
    a = ap.parse_args()

    if not a.material.exists():
        print(f"Arquivo não encontrado: {a.material}")
        return 1

    extra: dict = {"roteiro": {}, "narracao": {}, "legendas": {}}
    for chave, secao, nome in [("modo", "roteiro", "modo"), ("episodios", "roteiro", "episodios"),
                               ("estilo", "roteiro", "estilo"), ("modelo", "roteiro", "modelo"),
                               ("voz", "narracao", "voz"), ("narracao", "narracao", "motor"),
                               ("perfil", "roteiro", "perfil"), ("instrucoes", "roteiro", "instrucoes"),
                               ("emocao", "narracao", "emocao"), ("velocidade", "narracao", "velocidade"),
                               ("alinhamento", "legendas", "alinhamento")]:
        valor = getattr(a, chave)
        if valor is not None:
            extra[secao][nome] = valor
    if a.voz:
        extra["narracao"]["_voz_explicita"] = True
    if a.velocidade:
        extra["narracao"]["_velocidade_explicita"] = True
    cfg = carregar(a.config, extra)
    so = {int(x) for x in a.so.split(",")} if a.so else None

    try:
        Pipeline(cfg, a.material, a.refazer or "", so).rodar(a.so_roteiro)
    except KeyboardInterrupt:
        print("\nInterrompido. O que já ficou pronto foi salvo; rode de novo para continuar.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
