"""Perfis de personalidade do narrador (também na página Personalidades da interface).
Rode na pasta do DoomResume.exe:

  python recursos\\app\\perfis.py                      lista os perfis (prontos e seus)
  python recursos\\app\\perfis.py --tracos             lista todos os traços e emoções disponíveis
  python recursos\\app\\perfis.py --ver tsundere       mostra o que o perfil manda para o roteiro e para a voz
  python recursos\\app\\perfis.py --criar "Meu perfil" --tracos-ids rabugento,nerd --emocao tedio --intensidade 4 \
        --ritmo rapido --girias 2 --humor 3 --bordao "Lá vem você de novo" --voz vovo
  python recursos\\app\\perfis.py --remover meu_perfil

Depois use: python recursos\\app\\gerar.py apostila.pdf --perfil tsundere
"""
from __future__ import annotations

import argparse
import sys

from doomresume.inicio import preparar

preparar()

from doomresume import personalidades as P  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Perfis de personalidade do narrador.")
    ap.add_argument("--tracos", action="store_true", help="lista traços e emoções")
    ap.add_argument("--ver", metavar="ID")
    ap.add_argument("--criar", metavar="NOME")
    ap.add_argument("--tracos-ids", default="", help="ids separados por vírgula")
    ap.add_argument("--emocao", default="")
    ap.add_argument("--intensidade", type=int, default=3)
    ap.add_argument("--ritmo", default="normal", choices=list(P.ritmos()))
    ap.add_argument("--girias", type=int, default=1)
    ap.add_argument("--humor", type=int, default=2)
    ap.add_argument("--bordao", default="")
    ap.add_argument("--voz", default="")
    ap.add_argument("--descricao", default="", help="texto livre extra")
    ap.add_argument("--remover", metavar="ID")
    a = ap.parse_args()

    if a.tracos:
        for g in P.catalogo_tracos():
            print(f"\n== {g['rotulo']} ({g['id']})")
            for t in g["tracos"]:
                print(f"  {t['emoji']} {t['id']:20} {t['rotulo']}: {t['descricao']}")
    elif a.ver:
        c = P.compilar(P.obter_perfil(a.ver))
        print(f"--- Para o roteiro ---\n{c['personalidade']}\n\n--- Para a voz ---\n{c['emocao']}\n"
              f"\nVelocidade: {c['velocidade']}   Voz: {c['voz'] or '(a do config)'}")
    elif a.criar:
        p = P.salvar_perfil({"nome": a.criar, "tracos": [t for t in a.tracos_ids.split(",") if t],
                             "emocao": a.emocao, "intensidade": a.intensidade, "ritmo": a.ritmo,
                             "girias": a.girias, "humor": a.humor, "bordao": a.bordao, "voz": a.voz,
                             "descricao_livre": a.descricao})
        print(f"Perfil salvo: {p.id}. Use: python recursos\\app\\gerar.py apostila.pdf --perfil {p.id}")
    elif a.remover:
        P.remover_perfil(a.remover)
        print("Removido.")
    else:
        for p in P.todos_perfis():
            tipo = "pronto" if p.pronto else "seu"
            print(f"{p.emoji} {p.id:22} {p.nome:30} ({tipo}) voz: {p.voz or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
