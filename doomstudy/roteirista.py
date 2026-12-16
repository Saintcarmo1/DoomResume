"""Transforma o texto do material em uma série de roteiros (ou um roteiro único).

Etapas (cada uma é uma chamada ao LLM local):
1. resumir: cada bloco do PDF vira uma lista de tópicos e pontos-chave;
2. planejar: todos os pontos viram um plano de série que cobre o assunto inteiro, em ordem;
3. escrever: cada episódio vira um roteiro falado, curto e no estilo escolhido.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from .config import RAIZ, Secao
from .leitura import dividir_em_blocos
from .llm import Ollama
from .modelos import Fala, Roteiro

PALAVRAS_POR_SEGUNDO = 2.7  # ritmo de narração rápida com velocidade ~1.15

ESQUEMA_RESUMO = {
    "type": "object",
    "properties": {
        "topicos": {"type": "array", "items": {
            "type": "object",
            "properties": {"titulo": {"type": "string"},
                           "pontos": {"type": "array", "items": {"type": "string"}}},
            "required": ["titulo", "pontos"]}}},
    "required": ["topicos"],
}

ESQUEMA_PLANO = {
    "type": "object",
    "properties": {
        "titulo_serie": {"type": "string"},
        "episodios": {"type": "array", "items": {
            "type": "object",
            "properties": {"titulo": {"type": "string"},
                           "pontos": {"type": "array", "items": {"type": "string"}}},
            "required": ["titulo", "pontos"]}}},
    "required": ["titulo_serie", "episodios"],
}

ESQUEMA_ROTEIRO = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "falas": {"type": "array", "items": {
            "type": "object",
            "properties": {"texto": {"type": "string"}, "imagem": {"type": "string"}},
            "required": ["texto", "imagem"]}}},
    "required": ["titulo", "falas"],
}


def _sistema(estilo: str) -> str:
    base = (RAIZ / "prompts" / "sistema.md").read_text(encoding="utf-8")
    arq = RAIZ / "prompts" / "estilos" / f"{estilo}.md"
    if not arq.exists():
        raise FileNotFoundError(f"Estilo '{estilo}' não existe em prompts/estilos/")
    return base.replace("{estilo}", arq.read_text(encoding="utf-8"))


class Roteirista:
    def __init__(self, cfg: Secao, log: Callable[[str], None] = print):
        r = cfg.roteiro
        self.cfg = r
        self.llm = Ollama(r.url, r.modelo, r.temperatura, r.contexto)
        self.sistema = _sistema(r.estilo)
        self.log = log

    # 1) resumir -----------------------------------------------------------
    def resumir(self, texto: str) -> list[dict]:
        blocos = dividir_em_blocos(texto, int(self.cfg.tamanho_bloco))
        topicos: list[dict] = []
        for i, bloco in enumerate(blocos, 1):
            self.log(f"  resumindo parte {i}/{len(blocos)} do material...")
            resp = self.llm.json(
                "Você extrai o conteúdo didático de materiais de estudo. Responda só com JSON.",
                "Leia o trecho abaixo e liste os tópicos que ele ensina, cada um com seus pontos-chave "
                "(definições, causas, consequências, exemplos, fórmulas, datas, nomes importantes). "
                "Seja fiel ao texto, ignore sumário, referências e cabeçalhos.\n\n"
                f"TRECHO {i}/{len(blocos)}:\n\"\"\"\n{bloco}\n\"\"\"",
                ESQUEMA_RESUMO)
            topicos.extend(t for t in resp.get("topicos", []) if t.get("pontos"))
        return topicos

    # 2) planejar ----------------------------------------------------------
    def planejar(self, topicos: list[dict]) -> dict:
        modo = self.cfg.modo
        conteudo = json.dumps(topicos, ensure_ascii=False, indent=1)
        if modo == "unico":
            pedido = ("Organize TODO esse conteúdo em UM único vídeo (um episódio), em ordem lógica, "
                      f"para caber em cerca de {self.cfg.segundos_video_unico} segundos de narração. "
                      "Mantenha os pontos mais importantes.")
        else:
            n = self.cfg.episodios
            qtd = (f"exatamente {n} episódios" if str(n).isdigit() else
                   f"quantos episódios forem necessários (no máximo {self.cfg.max_episodios})")
            pedido = (f"Planeje uma SÉRIE de vídeos curtos que, juntos, cubram o assunto INTEIRO, "
                      f"com {qtd}. Cada episódio tem cerca de {self.cfg.segundos_por_video} segundos, "
                      "então cabe 1 ideia central com 2 a 5 pontos. Ordem didática: do básico ao "
                      "avançado, cada episódio apoiado no anterior. Não repita pontos entre episódios "
                      "e não deixe nenhum ponto importante de fora.")
        return self.llm.json(self.sistema, f"{pedido}\n\nCONTEÚDO DO MATERIAL:\n{conteudo}",
                             ESQUEMA_PLANO)

    # 3) escrever ----------------------------------------------------------
    def escrever(self, plano: dict, indice: int) -> Roteiro:
        eps = plano["episodios"]
        ep = eps[indice]
        total = len(eps)
        unico = self.cfg.modo == "unico"
        segundos = self.cfg.segundos_video_unico if unico else self.cfg.segundos_por_video
        palavras = int(segundos * PALAVRAS_POR_SEGUNDO)
        contexto = ""
        if not unico:
            anteriores = "; ".join(e["titulo"] for e in eps[:indice]) or "nenhum (este é o primeiro)"
            proximo = eps[indice + 1]["titulo"] if indice + 1 < total else "nenhum (este é o último)"
            contexto = (f"Este é o episódio {indice + 1} de {total} da série \"{plano['titulo_serie']}\". "
                        f"Episódios anteriores: {anteriores}. Próximo episódio: {proximo}.\n")
        pedido = (
            f"{contexto}Escreva o roteiro narrado do vídeo \"{ep['titulo']}\".\n"
            f"Ele precisa ensinar estes pontos:\n- " + "\n- ".join(ep["pontos"]) + "\n\n"
            f"Tamanho: cerca de {palavras} palavras no total (uns {segundos} segundos falados).\n"
            "Divida em 'falas': cada fala é UMA frase curta (até ~20 palavras). "
            "A primeira fala é o gancho. "
            "Em 'imagem' coloque UMA palavra-chave simples, sem acento, em minúsculas, de um meme ou "
            "imagem que combinaria com a fala (ex.: 'chocado', 'celula', 'dinheiro', 'explosao'), ou "
            "deixe vazio. Use imagem em no máximo uma a cada três falas.\n"
            "O 'titulo' deve ser curto e chamativo (até 6 palavras)."
        )
        resp = self.llm.json(self.sistema, pedido, ESQUEMA_ROTEIRO)
        falas = [Fala(texto=f["texto"].strip(), imagem=f.get("imagem", "").strip().lower())
                 for f in resp["falas"] if f.get("texto", "").strip()]
        return Roteiro(numero=indice + 1, total=total, titulo=resp.get("titulo") or ep["titulo"],
                       falas=falas, pontos=ep["pontos"])

    def liberar(self) -> None:
        self.llm.liberar_vram()


def salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def ler_json(caminho: Path):
    return json.loads(caminho.read_text(encoding="utf-8"))
