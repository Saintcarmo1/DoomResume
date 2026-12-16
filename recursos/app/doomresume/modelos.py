"""Estruturas de dados que passam de uma etapa para outra do pipeline."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Fala:
    texto: str
    imagem: str = ""          # palavra-chave de imagem/meme para aparecer nessa fala
    inicio: float = 0.0       # preenchido depois da narração (segundos)
    fim: float = 0.0
    quem: str = ""            # modo diálogo: "a" (quem explica) ou "b" (quem pergunta); "" = narrador
    tipo: str = ""            # "" fala normal; "quiz_pergunta" / "quiz_resposta" (só na narração)


@dataclass
class Roteiro:
    numero: int
    total: int
    titulo: str
    falas: list[Fala]
    pontos: list[str] = field(default_factory=list)  # o que esse vídeo precisa ensinar
    formato: str = "narrador"                         # narrador | dialogo
    quiz: dict[str, Any] | None = None                # {"pergunta", "opcoes": [3], "correta": 0..2}
    ganchos: list[str] = field(default_factory=list)  # opções de primeira fala para escolher
    titulos: list[str] = field(default_factory=list)  # opções de título para escolher
    idioma: str = ""                                  # código do idioma em que foi escrito ("" = pt-BR)

    def texto_completo(self) -> str:
        return " ".join(f.texto for f in self.falas)

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> "Roteiro":
        campos = Fala.__dataclass_fields__
        falas = [Fala(**{k: v for k, v in f.items() if k in campos}) if isinstance(f, dict) else Fala(texto=str(f))
                 for f in d["falas"]]
        return cls(numero=d["numero"], total=d["total"], titulo=d["titulo"], falas=falas,
                   pontos=list(d.get("pontos", [])), formato=d.get("formato") or "narrador",
                   quiz=quiz_valido(d.get("quiz")), ganchos=list(d.get("ganchos") or []),
                   titulos=list(d.get("titulos") or []))

    @property
    def dialogo(self) -> bool:
        return any(f.quem == "b" for f in self.falas)


LETRAS = "ABC"


def quiz_valido(q: Any) -> dict[str, Any] | None:
    """Quiz com pergunta, 3 opções não vazias e a correta entre elas; senão None."""
    if not isinstance(q, dict):
        return None
    pergunta = str(q.get("pergunta") or "").strip()
    opcoes = [str(o).strip() for o in (q.get("opcoes") or [])][:3]
    try:
        correta = int(q.get("correta", 0))
    except (TypeError, ValueError):
        return None
    if not pergunta or len(opcoes) != 3 or not all(opcoes) or not 0 <= correta < 3:
        return None
    return {"pergunta": pergunta, "opcoes": opcoes, "correta": correta}


def falas_do_quiz(quiz: dict[str, Any] | None, idioma: str | None = None) -> list[Fala]:
    """As duas falas narradas no fim do vídeo: a pergunta com as opções e, depois da contagem, a resposta."""
    from .idiomas import info
    q = quiz_valido(quiz)
    if not q:
        return []
    pergunta, resposta = info(idioma)["quiz"]
    o = [x.rstrip(".!?") for x in q["opcoes"]]
    c = q["correta"]
    return [Fala(texto=pergunta.format(pergunta=q["pergunta"].rstrip("?¿ ").lstrip("¿"), a=o[0], b=o[1], c=o[2]),
                 tipo="quiz_pergunta"),
            Fala(texto=resposta.format(letra=LETRAS[c], certa=o[c]), tipo="quiz_resposta")]


@dataclass
class Palavra:
    texto: str
    inicio: float
    fim: float
