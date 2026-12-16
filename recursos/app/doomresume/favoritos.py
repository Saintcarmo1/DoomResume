"""Estilos de roteiro e os 3 favoritos da tela Novo.

Estilo = o jeito de contar (brainrot, fofoca...): um texto que vai para o roteirista.
  - os que vêm com o programa: recursos/app/prompts/estilos/<id>.md
  - os seus (criados ou editados na tela): recursos/estilos/<id>.md. Um seu com o mesmo id de um de
    fábrica vale no lugar dele; apagar o seu volta o de fábrica.

Favorito = uma combinação pronta (estilo + personalidade + voz + velocidade), com nome e emoji.
São 3 espaços, guardados em recursos/favoritos.json. Um espaço pode estar vazio (None).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .config import APP, RECURSOS

ESTILOS_FABRICA = APP / "prompts" / "estilos"
ESTILOS_MEUS = RECURSOS / "estilos"
ARQ_FAVORITOS = RECURSOS / "favoritos.json"
ESPACOS = 3

NOMES = {"brainrot": "Brainrot", "fofoca": "Fofoca", "professor_maluco": "Professor maluco"}
EMOJIS = {"brainrot": "🧠", "fofoca": "💅", "professor_maluco": "🧪"}
CAMPOS = ("nome", "emoji", "estilo", "perfil", "voz", "velocidade")


def gerar_id(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def _nome_do_texto(eid: str, texto: str) -> str:
    """'Estilo "fofoca/storytime":' na primeira linha vira o nome; senão o id bonitinho."""
    if eid in NOMES:
        return NOMES[eid]
    m = re.match(r"\s*#\s*(.+)", texto)
    if m:
        return m.group(1).strip()
    return eid.replace("_", " ").capitalize()


# ----------------------------------------------------------------------------- estilos
def caminho_estilo(eid: str) -> Path | None:
    for pasta in (ESTILOS_MEUS, ESTILOS_FABRICA):
        arq = pasta / f"{eid}.md"
        if arq.is_file():
            return arq
    return None


def estilos() -> list[dict]:
    """[{id, nome, texto, origem: fabrica|meu|editado}] — os de fábrica primeiro."""
    out: dict[str, dict] = {}
    for arq in sorted(ESTILOS_FABRICA.glob("*.md")):
        texto = arq.read_text(encoding="utf-8")
        out[arq.stem] = {"id": arq.stem, "nome": _nome_do_texto(arq.stem, texto), "texto": texto,
                         "origem": "fabrica"}
    if ESTILOS_MEUS.is_dir():
        for arq in sorted(ESTILOS_MEUS.glob("*.md")):
            texto = arq.read_text(encoding="utf-8")
            origem = "editado" if arq.stem in out else "meu"
            out[arq.stem] = {"id": arq.stem, "nome": _nome_do_texto(arq.stem, texto), "texto": texto,
                             "origem": origem}
    return list(out.values())


def salvar_estilo(nome: str, texto: str, eid: str = "", novo: bool = False) -> dict:
    """Cria ou edita um estilo seu. Editar um de fábrica guarda a sua versão em recursos/estilos/."""
    nome, texto = nome.strip(), texto.strip()
    if not nome:
        raise ValueError("Dê um nome ao estilo.")
    if len(texto) < 20:
        raise ValueError("Descreva o estilo com um pouco mais de detalhe (como o narrador conta, o tom, como começa e termina).")
    eid = gerar_id(eid or nome)
    if not eid:
        raise ValueError("Use letras ou números no nome do estilo.")
    if novo and caminho_estilo(eid) is not None:
        raise ValueError("Já existe um estilo com esse nome. Escolha outro nome ou edite o que já existe.")
    if eid not in NOMES:  # o nome dos de fábrica é fixo; o dos seus vai na primeira linha
        texto = re.sub(r"^\s*#.*\n?", "", texto)
        texto = f"# {nome}\n{texto}"
    ESTILOS_MEUS.mkdir(parents=True, exist_ok=True)
    (ESTILOS_MEUS / f"{eid}.md").write_text(texto + "\n", encoding="utf-8")
    return next(e for e in estilos() if e["id"] == eid)


def apagar_estilo(eid: str) -> None:
    """Apaga o seu estilo (ou a sua edição de um de fábrica, que volta ao original)."""
    (ESTILOS_MEUS / f"{gerar_id(eid)}.md").unlink(missing_ok=True)


# ----------------------------------------------------------------------------- favoritos
def padrao(estilo_atual: str = "brainrot", voz: str = "", velocidade: float = 1.12) -> list[dict | None]:
    """Na primeira vez, os 3 espaços começam com os 3 estilos de fábrica (como era a linha Estilo)."""
    ids = [e["id"] for e in estilos() if e["origem"] != "meu"]
    ordem = [e for e in ("brainrot", "fofoca", "professor_maluco") if e in ids] + \
            [e for e in ids if e not in NOMES]
    out: list[dict | None] = []
    for eid in ordem[:ESPACOS]:
        out.append({"nome": NOMES.get(eid, eid.replace("_", " ").capitalize()), "emoji": EMOJIS.get(eid, "⭐"),
                    "estilo": eid, "perfil": "", "voz": voz, "velocidade": float(velocidade)})
    return out + [None] * (ESPACOS - len(out))


def _limpar(f) -> dict | None:
    if not isinstance(f, dict) or not f.get("estilo"):
        return None
    d = {k: f.get(k) for k in CAMPOS}
    d["nome"] = str(d["nome"] or NOMES.get(d["estilo"], d["estilo"])).strip()[:40]
    d["emoji"] = str(d["emoji"] or "⭐").strip()[:8]
    d["perfil"] = str(d["perfil"] or "")
    d["voz"] = str(d["voz"] or "")
    try:
        d["velocidade"] = min(max(float(d["velocidade"]), 0.5), 2.0)
    except (TypeError, ValueError):
        d["velocidade"] = 1.12
    return d


def ler(voz: str = "", velocidade: float = 1.12) -> list[dict | None]:
    try:
        dados = json.loads(ARQ_FAVORITOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao(voz=voz, velocidade=velocidade)
    lista = [_limpar(f) for f in (dados.get("favoritos") or [])][:ESPACOS]
    return lista + [None] * (ESPACOS - len(lista))


def salvar(lista: list) -> list[dict | None]:
    if not isinstance(lista, list) or len(lista) > ESPACOS:
        raise ValueError(f"São {ESPACOS} favoritos.")
    limpos = [_limpar(f) for f in lista] + [None] * (ESPACOS - len(lista))
    existentes = {e["id"] for e in estilos()}
    for f in limpos:
        if f and f["estilo"] not in existentes:
            raise ValueError(f"O estilo '{f['estilo']}' não existe mais.")
    ARQ_FAVORITOS.parent.mkdir(parents=True, exist_ok=True)
    ARQ_FAVORITOS.write_text(json.dumps({"favoritos": limpos}, ensure_ascii=False, indent=2), encoding="utf-8")
    return limpos
