"""Fundo com personagens animados (fase 2, ainda não implementado).

Ideia: cada fala do roteiro ganha um campo `personagem`; o roteirista escreve diálogos entre
personagens; cada personagem tem voz própria no TTS e um conjunto de sprites (boca aberta/
fechada, poses). Este provedor monta o vídeo dos personagens por cima de um cenário usando os
tempos de cada fala (e o volume do áudio para mexer a boca), e devolve um `Fundo`.
"""
from __future__ import annotations

from pathlib import Path

from ..config import Secao
from ..modelos import Roteiro
from . import Fundo, ProvedorFundo


class Personagens(ProvedorFundo):
    def __init__(self, cfg: Secao):
        self.cfg = cfg

    def preparar(self, roteiro: Roteiro, duracao: float, pasta_ep: Path) -> Fundo:
        raise NotImplementedError("Fundo com personagens chega na fase 2. Use fundo.tipo: gameplay.")
