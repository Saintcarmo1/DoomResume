"""Motores de narração (TTS). Todos geram áudio mono float32 numa taxa fixa.

Para adicionar uma voz nova (ex.: XTTS clonando a sua voz, ou uma voz por personagem),
crie uma classe com `taxa` e `falar(texto) -> np.ndarray` e registre em `criar_motor`.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from ..config import Secao
from ..modelos import Roteiro


class MotorTTS:
    taxa: int = 24000

    def falar(self, texto: str) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def liberar(self) -> None:
        pass


def criar_motor(cfg: Secao) -> MotorTTS:
    n = cfg.narracao
    if n.motor == "kokoro":
        from .kokoro_tts import KokoroTTS
        return KokoroTTS(n.voz, n.velocidade, n.dispositivo)
    if n.motor == "piper":
        from .piper_tts import PiperTTS
        return PiperTTS(n.piper_modelo, n.velocidade)
    if n.motor == "espeak":
        from .espeak_tts import EspeakTTS
        return EspeakTTS(n.velocidade)
    raise ValueError(f"Motor de narração desconhecido: {n.motor}")


def narrar_roteiro(motor: MotorTTS, roteiro: Roteiro, destino: Path, pausa: float) -> float:
    """Gera a narração do roteiro inteiro, preenche inicio/fim de cada fala, retorna a duração."""
    pedacos = []
    silencio = np.zeros(int(motor.taxa * pausa), dtype=np.float32)
    t = 0.0
    for fala in roteiro.falas:
        audio = _aparar(motor.falar(fala.texto), motor.taxa)
        fala.inicio = t
        t += len(audio) / motor.taxa
        fala.fim = t
        pedacos += [audio, silencio]
        t += pausa
    audio = np.concatenate(pedacos) if pedacos else np.zeros(1, dtype=np.float32)
    pico = float(np.max(np.abs(audio))) or 1.0
    audio = audio / pico * 0.95
    destino.parent.mkdir(parents=True, exist_ok=True)
    sf.write(destino, audio, motor.taxa)
    return len(audio) / motor.taxa


def _aparar(audio: np.ndarray, taxa: int, limiar: float = 0.01) -> np.ndarray:
    """Remove silêncio do começo e do fim (deixa o ritmo mais frenético)."""
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    ativo = np.where(np.abs(audio) > limiar)[0]
    if len(ativo) == 0:
        return audio
    margem = int(0.03 * taxa)
    return audio[max(0, ativo[0] - margem): ativo[-1] + margem]
