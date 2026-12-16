"""Camada visual de fundo. Hoje: gameplay. Depois: personagens animados.

Cada provedor recebe o roteiro já narrado (com o tempo de cada fala) e devolve um
`Fundo`: as entradas do ffmpeg e o filtro que produz um vídeo vertical no rótulo [fundo].
Um provedor de personagens vai usar `roteiro.falas[i].inicio/fim` (e, no futuro, qual
personagem fala cada frase) para animar bocas, trocar poses etc., e devolver o vídeo pronto.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..config import Secao
from ..modelos import Roteiro


@dataclass
class Fundo:
    entradas: list[list[str]] = field(default_factory=list)  # argumentos por entrada, ex. ["-ss","10","-i","x.mp4"]
    filtro: str = ""          # usa {0}, {1}... como índice das entradas; deve terminar em [fundo]
    audio: str | None = None  # rótulo de áudio do fundo (ex.: som do gameplay), se houver


class ProvedorFundo:
    def preparar(self, roteiro: Roteiro, duracao: float, pasta_ep: Path) -> Fundo:  # pragma: no cover
        raise NotImplementedError


def criar_provedor(cfg: Secao, semente: int | None = None) -> ProvedorFundo:
    tipo = cfg.fundo.tipo
    if tipo == "gameplay":
        from .gameplay import Gameplay
        return Gameplay(cfg, semente)
    if tipo == "personagens":
        from .personagens import Personagens
        return Personagens(cfg)
    raise ValueError(f"Tipo de fundo desconhecido: {tipo}")
