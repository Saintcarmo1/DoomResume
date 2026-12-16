"""Transforma o texto do material em uma série de roteiros (ou um roteiro único).

Etapas (cada uma é uma chamada ao LLM local):
1. resumir: cada bloco do PDF vira uma lista de tópicos e pontos-chave;
2. planejar: todos os pontos viram um plano de série que cobre o assunto inteiro, em ordem;
3. escrever: cada episódio vira um roteiro falado, curto e no estilo escolhido.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

from .config import APP, Secao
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
    from .favoritos import caminho_estilo
    base = (APP / "prompts" / "sistema.md").read_text(encoding="utf-8")
    arq = caminho_estilo(estilo)  # um seu (recursos/estilos/) ou um de fábrica (recursos/app/prompts/estilos/)
    if arq is None:
        raise FileNotFoundError(f"O estilo '{estilo}' não existe (nem em recursos/estilos/ nem em recursos/app/prompts/estilos/)")
    texto = re.sub(r"^\s*#[^\n]*\n", "", arq.read_text(encoding="utf-8"))  # "# Nome" é só para a tela
    return base.replace("{estilo}", texto)


def juntar_episodios(eps: list[dict], limite: int) -> list[dict]:
    """O modelo passou do limite: junta os vizinhos com menos pontos até caber (nada é jogado fora)."""
    eps = [dict(e, pontos=list(e.get("pontos") or [])) for e in eps]
    while len(eps) > max(1, limite):
        i = min(range(len(eps) - 1), key=lambda k: len(eps[k]["pontos"]) + len(eps[k + 1]["pontos"]))
        a, b = eps[i], eps.pop(i + 1)
        a["pontos"] += [p for p in b["pontos"] if p not in a["pontos"]]
    return eps


class Roteirista:
    def __init__(self, cfg: Secao, log: Callable[[str], None] = print):
        r = cfg.roteiro
        self.cfg = r
        self.llm = Ollama(r.url, r.modelo, r.temperatura, r.contexto)
        self.sistema = _sistema(r.estilo)
        personalidade = (r.get("personalidade") or "").strip()
        if personalidade:
            self.sistema += f"\n\nPersonalidade do narrador:\n{personalidade}\n"
        instrucoes = (r.get("instrucoes") or "").strip()
        self.instrucoes = f"\n\nPedidos do usuário, siga à risca:\n{instrucoes}\n" if instrucoes else ""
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
                "Seja fiel ao texto: use SÓ o que está escrito no trecho, não complete com o que você sabe "
                "do assunto e não crie tópicos que o trecho não ensina. Ignore sumário, referências e "
                "cabeçalhos. Trecho curto tem poucos tópicos.\n\n"
                f"TRECHO {i}/{len(blocos)}:\n\"\"\"\n{bloco}\n\"\"\"",
                ESQUEMA_RESUMO)
            topicos.extend(t for t in resp.get("topicos", []) if t.get("pontos"))
        return topicos

    # 2) planejar ----------------------------------------------------------
    def limite_episodios(self, caracteres: int | None) -> int:
        """No automático: 1 vídeo para cada `caracteres_por_video` do material (no mínimo 1, no máximo
        max_episodios). Sem isso o modelo enchia a série até o máximo mesmo com um texto pequeno."""
        maximo = int(self.cfg.max_episodios)
        if not caracteres:
            return maximo
        por_video = int(self.cfg.get("caracteres_por_video") or 5000)
        return max(1, min(maximo, round(caracteres / por_video) or 1))

    def planejar(self, topicos: list[dict], caracteres: int | None = None) -> dict:
        modo = self.cfg.modo
        conteudo = json.dumps(topicos, ensure_ascii=False, indent=1)
        if modo == "unico":
            pedido = ("Organize TODO esse conteúdo em UM único vídeo (um episódio), em ordem lógica, "
                      f"para caber em cerca de {self.cfg.segundos_video_unico} segundos de narração. "
                      "Mantenha os pontos mais importantes.")
        else:
            n = self.cfg.episodios
            fixo = str(n).isdigit() and int(n) > 0
            limite = int(n) if fixo else self.limite_episodios(caracteres)
            qtd = (f"exatamente {n} episódios" if fixo else
                   f"no máximo {limite} episódio{'s' if limite > 1 else ''} (menos, se o conteúdo for pouco: "
                   "nunca estique um assunto pequeno em muitos vídeos)")
            pedido = (f"Planeje uma SÉRIE de vídeos curtos que, juntos, cubram o assunto INTEIRO, "
                      f"com {qtd}. Cada episódio tem cerca de {self.cfg.segundos_por_video} segundos, "
                      "então cabe 1 ideia central com 2 a 5 pontos. Ordem didática: do básico ao "
                      "avançado, cada episódio apoiado no anterior. Não repita pontos entre episódios "
                      "e não deixe nenhum ponto importante de fora. Use SÓ o conteúdo abaixo: não "
                      "acrescente assuntos que o material não traz.")
        plano = self.llm.json(self.sistema, f"{pedido}{self.instrucoes}\n\nCONTEÚDO DO MATERIAL:\n{conteudo}",
                              ESQUEMA_PLANO)
        if modo != "unico" and not fixo:
            plano["episodios"] = juntar_episodios(plano.get("episodios") or [], limite)
        return plano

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
        n_falas = max(6, round(palavras / 10))
        pedido = (
            f"{contexto}Escreva o roteiro narrado do vídeo \"{ep['titulo']}\".\n"
            f"Ele precisa ensinar estes pontos:\n- " + "\n- ".join(ep["pontos"]) + "\n\n"
            f"TAMANHO OBRIGATÓRIO: {palavras} palavras no total, divididas em {n_falas} falas "
            f"(uns {segundos} segundos falados). Roteiro curto demais é inaceitável: desenvolva cada "
            "ponto com exemplo, comparação besta e consequência, sem puxar assuntos que não estão "
            "nesses pontos.\n"
            "Cada fala é UMA frase de 8 a 14 palavras. A primeira fala é o gancho. "
            "Não use aspas nem parênteses.\n"
            "Em 'imagem' coloque UMA palavra-chave simples, sem acento, em minúsculas, de um meme ou "
            "imagem que combinaria com a fala (ex.: 'chocado', 'celula', 'dinheiro', 'explosao'), ou "
            "deixe vazio. Use imagem em no máximo uma a cada três falas.\n"
            "O 'titulo' deve ser curto e chamativo (até 6 palavras), sem número de parte."
            + self.instrucoes
        )
        resp = self.llm.json(self.sistema, pedido, ESQUEMA_ROTEIRO)
        total_palavras = sum(len(f.get("texto", "").split()) for f in resp["falas"])
        if total_palavras < palavras * 0.75:  # o modelo costuma encurtar: pede para expandir uma vez
            self.log(f"   roteiro curto ({total_palavras} de {palavras} palavras), pedindo para expandir...")
            atual = json.dumps(resp, ensure_ascii=False)
            resp2 = self.llm.json(
                self.sistema,
                f"{pedido}\n\nEste foi o seu rascunho, com só {total_palavras} palavras:\n{atual}\n\n"
                f"Reescreva EXPANDINDO para {palavras} palavras em {n_falas} falas, mantendo o mesmo estilo "
                "e acrescentando explicações, exemplos e piadas sobre os mesmos pontos.",
                ESQUEMA_ROTEIRO)
            if sum(len(f.get("texto", "").split()) for f in resp2["falas"]) > total_palavras:
                resp = resp2
        falas = [Fala(texto=limpar_fala(f["texto"]), imagem=f.get("imagem", "").strip().lower())
                 for f in resp["falas"] if limpar_fala(f.get("texto", ""))]
        return Roteiro(numero=indice + 1, total=total,
                       titulo=limpar_titulo(resp.get("titulo") or ep["titulo"]),
                       falas=falas, pontos=ep["pontos"])

    def liberar(self) -> None:
        self.llm.liberar_vram()


ASPAS = "\"'“”‘’«»`´"


def limpar_fala(texto: str) -> str:
    """Tira aspas e parênteses (a voz lê esquisito e a legenda fica feia)."""
    texto = re.sub(r"[()\[\]]", "", texto)
    palavras = [w.strip(ASPAS) for w in texto.split()]
    return " ".join(w for w in palavras if w)


def limpar_titulo(titulo: str) -> str:
    """Remove "Parte 1", "(parte 2 de 5)" etc. do título: o número da parte já aparece no vídeo."""
    titulo = re.sub(r"[\s:,\-–—|]*\(?\s*parte\s*\d+(\s*(de|/)\s*\d+)?\s*\)?[\s:,\-–—|]*", " ",
                    titulo, flags=re.IGNORECASE)
    return limpar_fala(titulo).strip(" :-–—|") or titulo


def salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def ler_json(caminho: Path):
    return json.loads(caminho.read_text(encoding="utf-8"))
