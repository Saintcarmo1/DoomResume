"""Personalidade do narrador: traços, emoções, perfis prontos e perfis montados por você.

Um perfil junta traços (ex. tsundere + impaciente), uma emoção dominante, intensidade, ritmo,
nível de gírias e de humor, um bordão e a voz preferida. `compilar(perfil)` transforma isso em:
  - personalidade: texto que o roteirista recebe (muda o jeito de escrever);
  - emocao: instrução de como a voz deve soar (usada pelo Qwen3-TTS);
  - velocidade: ritmo da fala.

Catálogo e perfis prontos: recursos/app/prompts/personalidades.yaml. Perfis seus: recursos/personalidades/<id>.yaml.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

import yaml

from .config import APP, RECURSOS, Secao

ARQ_CATALOGO = APP / "prompts" / "personalidades.yaml"
PASTA_PERFIS = RECURSOS / "personalidades"

INTENSIDADE = {1: ("de leve, quase sutil", "subtle"), 2: ("de forma moderada", "moderate"),
               3: ("de forma bem clara", "clear"), 4: ("de forma forte e marcante", "strong"),
               5: ("no máximo, completamente exagerado", "extreme, over the top")}
GIRIAS = {0: "Não use gírias.", 1: "Use poucas gírias.", 2: "Use gírias com frequência.",
          3: "Use muitas gírias e memes da internet brasileira."}
HUMOR = {0: "Sem piadas, tom sério.", 1: "Humor leve, de vez em quando.",
         2: "Bastante humor e comparações engraçadas.", 3: "Humor no máximo: piadas e absurdos o tempo todo."}


@dataclass
class Perfil:
    id: str
    nome: str
    emoji: str = "🎙️"
    tracos: list[str] = field(default_factory=list)
    emocao: str = ""            # id de um traço do grupo "emocao"
    intensidade: int = 3        # 1 a 5
    ritmo: str = "normal"       # lento | normal | rapido | frenetico
    girias: int = 1             # 0 a 3
    humor: int = 2              # 0 a 3
    bordao: str = ""
    voz: str = ""               # nome no banco de vozes (opcional)
    descricao_livre: str = ""   # qualquer coisa a mais, em texto livre
    pronto: bool = False        # True para os perfis que vêm com o programa

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> "Perfil":
        d = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        d.setdefault("id", gerar_id(d.get("nome", "perfil")))
        d.setdefault("nome", d["id"])
        return cls(**d)

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)


def gerar_id(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "perfil"


@lru_cache(maxsize=1)
def _dados() -> dict:
    return yaml.safe_load(ARQ_CATALOGO.read_text(encoding="utf-8"))


def catalogo_tracos() -> list[dict]:
    """Grupos de traços para a tela: [{id, rotulo, tracos: [{id, rotulo, emoji, descricao, ...}]}]."""
    return _dados()["grupos"]


def _indice() -> dict[str, dict]:
    return {t["id"]: {**t, "grupo": g["id"]} for g in catalogo_tracos() for t in g["tracos"]}


def ritmos() -> dict[str, float]:
    return dict(_dados()["ritmos"])


def perfis_prontos() -> list[Perfil]:
    return [Perfil.de_dict({**p, "pronto": True}) for p in _dados()["perfis_prontos"]]


def perfis_usuario() -> list[Perfil]:
    if not PASTA_PERFIS.exists():
        return []
    out = []
    for arq in sorted(PASTA_PERFIS.glob("*.yaml")):
        d = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        d["id"] = arq.stem
        out.append(Perfil.de_dict(d))
    return out


def todos_perfis() -> list[Perfil]:
    seus = perfis_usuario()
    ids = {p.id for p in seus}
    return seus + [p for p in perfis_prontos() if p.id not in ids]


def obter_perfil(pid: str) -> Perfil:
    for p in todos_perfis():
        if p.id == pid:
            return p
    raise KeyError(f"Perfil '{pid}' não existe. Perfis: {', '.join(p.id for p in todos_perfis())}")


def salvar_perfil(perfil: Perfil | dict) -> Perfil:
    p = perfil if isinstance(perfil, Perfil) else Perfil.de_dict(perfil)
    p.id = gerar_id(p.id or p.nome)
    p.pronto = False
    validos = _indice()
    desconhecidos = [t for t in p.tracos + ([p.emocao] if p.emocao else []) if t not in validos]
    if desconhecidos:
        raise ValueError(f"Traços desconhecidos: {', '.join(desconhecidos)}")
    p.intensidade = min(max(int(p.intensidade), 1), 5)
    p.girias = min(max(int(p.girias), 0), 3)
    p.humor = min(max(int(p.humor), 0), 3)
    if p.ritmo not in ritmos():
        raise ValueError(f"Ritmo inválido: {p.ritmo} (use {', '.join(ritmos())})")
    PASTA_PERFIS.mkdir(parents=True, exist_ok=True)
    dados = {k: v for k, v in p.para_dict().items() if k not in ("id", "pronto")}
    (PASTA_PERFIS / f"{p.id}.yaml").write_text(
        yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def remover_perfil(pid: str) -> None:
    arq = PASTA_PERFIS / f"{gerar_id(pid)}.yaml"
    if arq.exists():
        arq.unlink()


def compilar(perfil: Perfil | dict) -> dict[str, Any]:
    """Transforma o perfil em instruções: {"personalidade", "emocao", "velocidade", "voz"}."""
    p = perfil if isinstance(perfil, Perfil) else Perfil.de_dict(perfil)
    idx = _indice()
    tracos = [idx[t] for t in p.tracos if t in idx]
    emo = idx.get(p.emocao)
    nivel_txt, nivel_voz = INTENSIDADE[min(max(int(p.intensidade), 1), 5)]

    linhas = [f"O narrador é \"{p.nome}\". Interprete essa personalidade {nivel_txt}:"]
    linhas += [f"- {t['rotulo']}: {t['roteiro']}." for t in tracos]
    if emo:
        linhas.append(f"- Emoção dominante: {emo['rotulo']} ({emo['roteiro']}).")
    linhas.append(f"- {GIRIAS[min(max(int(p.girias), 0), 3)]}")
    linhas.append(f"- {HUMOR[min(max(int(p.humor), 0), 3)]}")
    if p.bordao:
        linhas.append(f"- Bordão: use a frase \"{p.bordao}\" uma vez por vídeo, no começo ou no fim.")
    if p.descricao_livre:
        linhas.append(f"- {p.descricao_livre.strip()}")
    linhas.append("A personalidade muda o JEITO de explicar, nunca o conteúdo: tudo continua correto e didático.")

    voz_partes = [t["voz"] for t in tracos if t.get("voz") and t["grupo"] != "fala"]
    voz_partes += [t["voz"] for t in tracos if t.get("voz") and t["grupo"] == "fala"]
    if emo:
        voz_partes.append(f"feeling {emo['voz']}")
    emocao = f"{', '.join(voz_partes)}; intensity: {nivel_voz}" if voz_partes else ""

    vel = ritmos().get(p.ritmo, 1.05)
    for t in tracos:  # traços como "zen" ou "hiperativo" ajustam o ritmo
        vel *= float(t.get("velocidade", 1.0))
    return {"personalidade": "\n".join(linhas), "emocao": emocao,
            "velocidade": round(vel, 3), "voz": p.voz}


def aplicar_no_config(cfg: Secao) -> None:
    """Se roteiro.perfil estiver definido, preenche personalidade, emoção, velocidade e voz
    que ainda não foram definidas explicitamente."""
    pid = (cfg.get("roteiro") or {}).get("perfil") or ""
    if not pid:
        return
    c = compilar(obter_perfil(pid))
    if not cfg["roteiro"].get("personalidade"):
        cfg["roteiro"]["personalidade"] = c["personalidade"]
    if not cfg["narracao"].get("emocao"):
        cfg["narracao"]["emocao"] = c["emocao"]
    if not cfg["narracao"].get("_velocidade_explicita"):
        cfg["narracao"]["velocidade"] = c["velocidade"]
    if c["voz"] and cfg["narracao"].get("motor") == "qwen" and not cfg["narracao"].get("_voz_explicita"):
        cfg["narracao"]["voz"] = c["voz"]
