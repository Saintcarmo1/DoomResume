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


@dataclass
class Roteiro:
    numero: int
    total: int
    titulo: str
    falas: list[Fala]
    pontos: list[str] = field(default_factory=list)  # o que esse vídeo precisa ensinar

    def texto_completo(self) -> str:
        return " ".join(f.texto for f in self.falas)

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> "Roteiro":
        falas = [Fala(**f) if isinstance(f, dict) else Fala(texto=str(f)) for f in d["falas"]]
        return cls(numero=d["numero"], total=d["total"], titulo=d["titulo"], falas=falas,
                   pontos=list(d.get("pontos", [])))


@dataclass
class Palavra:
    texto: str
    inicio: float
    fim: float
