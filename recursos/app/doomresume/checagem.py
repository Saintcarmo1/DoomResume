"""Confere o roteiro contra o material: aponta, em cada fala, os termos que não aparecem no texto
do PDF (números, nomes próprios e palavras de conteúdo). Não usa IA: é rápido e não erra para o
lado de esconder. Uma palavra marcada pode ser só uma comparação engraçada; quem decide é você."""
from __future__ import annotations

import re
import unicodedata

# Palavras longas comuns em qualquer roteiro (não são "conteúdo" que precise estar no material).
COMUNS = set("""
acontece acontecer agora ainda alguem algum alguma antes aquele aquela aquilo assim basicamente
bastante comeca comecar comigo como conseguir consegue contrario coisa coisas cuidado demais
depois desse dessa diferente diferenca dificil direito durante enquanto entao entender entende
entendeu escola esquece esquecer exatamente exemplo explicar explica explicando facil famoso
fazendo ficar fica funciona funcionar galera gente grande historia importante isso justamente
literalmente lembra lembrar mesmo minuto momento muito mundo nada naquele nenhum nossa normal
olha outro outra pensa pensar pergunta perguntar pessoa pessoas porque pouco precisa precisar
presta primeiro primeira proximo proxima prova quando qualquer quase realmente rapidinho resposta
resumo segredo segundo segunda seguinte sempre sendo serio simples simplesmente sobre sozinho
tambem tanto tipo todos todas trabalho verdade video videos voce voces vamos parte partes
assunto professor professora aluno aluna mano cara sacou entendi pronto beleza parecido certeza
incrivel maluco absurdo chocado chocante curiosidade curioso pergunta perguntas tudo nunca jeito
""".split())


# Terminações de verbo conjugado ("descobriu", "explicando", "mostraram"): verbos quase nunca são o
# conteúdo inventado; o que importa são nomes, números e termos técnicos.
VERBAIS = ("ou", "iu", "eu", "ando", "endo", "indo", "aram", "eram", "iram", "avam", "ava", "iam", "emos", "amos")


def _norm(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt.lower())
    return "".join(c for c in txt if not unicodedata.combining(c))


class Material:
    def __init__(self, texto: str):
        norm = _norm(texto)
        self.palavras = set(re.findall(r"[a-z0-9]+", norm))
        self.radicais = {p[:5] for p in self.palavras if len(p) >= 5}
        self.numeros = set(re.findall(r"\d+(?:[.,]\d+)?", norm))

    def tem(self, palavra: str) -> bool:
        p = _norm(palavra)
        if p in self.palavras:
            return True
        return len(p) >= 5 and p[:5] in self.radicais  # aceita flexões: celula/celulas, divide/divisao


def termos_suspeitos(fala: str, material: Material) -> list[str]:
    termos: list[str] = []
    for num in re.findall(r"\d+(?:[.,]\d+)?", fala):
        if _norm(num) not in material.numeros and num not in termos:
            termos.append(num)
    palavras = re.findall(r"[A-Za-zÀ-ÿ]+", fala)
    for k, p in enumerate(palavras):
        n = _norm(p)
        nome_proprio = p[:1].isupper() and k > 0 and len(n) >= 3
        conteudo = len(n) >= 7 and n not in COMUNS and not n.endswith(VERBAIS)
        if (nome_proprio or conteudo) and not material.tem(p) and p not in termos:
            termos.append(p)
    return termos[:6]


def conferir(falas: list[str], texto_material: str) -> list[dict]:
    m = Material(texto_material)
    return [{"termos": termos_suspeitos(f or "", m)} for f in falas]
