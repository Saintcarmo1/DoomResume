"""Banco de vozes do DoomResume (Qwen3-TTS). Também dá para fazer tudo na página Vozes da interface.
Rode na pasta do DoomResume.exe:

  python recursos\\app\\criar_vozes.py                         cria todas as vozes do catálogo que faltam (~22)
  python recursos\\app\\criar_vozes.py --listar                mostra o catálogo e quais vozes já existem
  python recursos\\app\\criar_vozes.py --so narrador_animado,gamer
  python recursos\\app\\criar_vozes.py --refazer gamer         recria (sai um timbre diferente; bom se não gostou)
  python recursos\\app\\criar_vozes.py --nova pirata "Old Brazilian pirate captain, raspy and loud, laughing"
  python recursos\\app\\criar_vozes.py --clonar minha_voz gravacao.m4a      (8 a 20 s de fala limpa; só a sua voz ou com permissão da pessoa)
  python recursos\\app\\criar_vozes.py --amostra gamer [--texto "..."] [--emocao "angry"]

As referências ficam em recursos/vozes/<nome>/referencia.wav: dá pra ouvir direto no Explorador.
"""
from __future__ import annotations

import argparse
import sys

from doomresume.inicio import preparar

preparar()

from doomresume import vozes  # noqa: E402
from doomresume.config import carregar  # noqa: E402


def listar() -> None:
    prontas = {v.nome: v for v in vozes.listar()}
    print(f"{'':2} {'nome':24} {'gênero':10} descrição")
    for v in vozes.catalogo():
        marca = "✔" if v.nome in prontas else "·"
        print(f"{marca:2} {v.nome:24} {v.genero:10} {v.descricao}")
    gravadas = [v for v in prontas.values() if v.origem == "gravacao"]
    for v in gravadas:
        print(f"{'✔':2} {v.nome:24} {'gravada':10} {v.descricao}")
    print(f"\n✔ = pronta ({len(prontas)}), · = falta criar. Arquivos em {vozes.BANCO}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Cria e gerencia o banco de vozes.")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--so", help="só estas vozes do catálogo, separadas por vírgula")
    ap.add_argument("--refazer", help="recria estas vozes (separadas por vírgula)")
    ap.add_argument("--nova", nargs=2, metavar=("NOME", "DESCRICAO"), help="cria uma voz nova por descrição")
    ap.add_argument("--clonar", nargs=2, metavar=("NOME", "ARQUIVO"), help="registra uma voz a partir de uma gravação")
    ap.add_argument("--amostra", metavar="NOME", help="gera uma frase de teste com a voz")
    ap.add_argument("--texto", help="texto da amostra, ou transcrição da gravação em --clonar")
    ap.add_argument("--emocao", help="emoção/estilo da amostra, ex. 'grumpy, muttering'")
    ap.add_argument("--genero", default="", help="masculina, feminina ou neutra (para --nova/--clonar)")
    a = ap.parse_args()
    cfg = carregar()

    if a.listar:
        listar()
    elif a.nova:
        v = vozes.criar_por_descricao(a.nova[0], a.nova[1], genero=a.genero, cfg=cfg)
        print(f"Pronta: {v.arquivo}")
    elif a.clonar:
        v = vozes.clonar_gravacao(a.clonar[0], a.clonar[1], texto=a.texto, genero=a.genero, cfg=cfg)
        print(f"Pronta: {v.arquivo}\nTexto reconhecido: {v.texto_referencia}")
    elif a.amostra:
        print(f"Amostra: {vozes.amostra(a.amostra, a.texto, a.emocao, cfg)}")
    elif a.refazer:
        vozes.criar_do_catalogo(a.refazer.split(","), refazer=True, cfg=cfg)
    else:
        feitas = vozes.criar_do_catalogo(a.so.split(",") if a.so else None, cfg=cfg)
        if feitas:
            print(f"\n{len(feitas)} voz(es) criadas em {vozes.BANCO}. Ouça os referencia.wav e escolha a sua.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
