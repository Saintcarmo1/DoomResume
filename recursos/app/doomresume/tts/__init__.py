"""Motores de narração (TTS). Todos geram áudio mono float32 numa taxa fixa.

Motores: qwen (padrão, vozes do banco em recursos/vozes/), kokoro, piper, espeak (teste).
Para adicionar outro motor, crie uma classe com `taxa` e `falar(texto) -> np.ndarray`
e registre em `criar_motor`.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from ..config import Secao
from ..modelos import Roteiro


class MotorTTS:
    taxa: int = 24000
    velocidade_externa: float = 1.0  # >1 acelera depois de gerar (para motores sem controle de velocidade)

    def falar(self, texto: str) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def liberar(self) -> None:
        pass


def criar_motor(cfg: Secao) -> MotorTTS:
    n = cfg.narracao
    if n.motor == "qwen":
        from .. import vozes
        problema = None
        try:
            import qwen_tts  # noqa: F401
        except ImportError:
            problema = "o Qwen3-TTS ainda não está instalado"
        if problema is None and not any(v.nome == n.voz for v in vozes.listar()):
            problema = f"a voz '{n.voz}' ainda não foi criada (página Vozes da interface)"
        if problema is None:
            from .qwen_tts import QwenTTS
            ref = vozes.referencia_com_emocao(vozes.obter(n.voz), n.get("emocao") or "", cfg)
            motor = QwenTTS(n.voz, n.qwen_modelo, n.dispositivo, float(n.qwen_temperatura), referencia=ref)
            motor.velocidade_externa = float(n.velocidade)
            return motor
        print(f"  Aviso: {problema}. Usando a voz antiga (Kokoro) por enquanto.")
        from .kokoro_tts import KokoroTTS
        return KokoroTTS(n.get("voz_reserva") or "pm_alex", n.velocidade, n.dispositivo)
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
    v = float(getattr(motor, "velocidade_externa", 1.0) or 1.0)
    if abs(v - 1.0) > 0.01:
        audio = acelerar(audio, motor.taxa, v)
        for fala in roteiro.falas:
            fala.inicio /= v
            fala.fim /= v
    pico = float(np.max(np.abs(audio))) or 1.0
    audio = audio / pico * 0.95
    destino.parent.mkdir(parents=True, exist_ok=True)
    sf.write(destino, audio, motor.taxa)
    return len(audio) / motor.taxa


def acelerar(audio: np.ndarray, taxa: int, fator: float) -> np.ndarray:
    """Muda a velocidade sem mudar o tom (filtro atempo do ffmpeg)."""
    import subprocess
    import tempfile

    fator = min(max(fator, 0.5), 2.0)
    with tempfile.TemporaryDirectory() as tmp:
        ent, sai = Path(tmp) / "in.wav", Path(tmp) / "out.wav"
        sf.write(ent, audio, taxa)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ent), "-filter:a", f"atempo={fator:.3f}",
                        "-ar", str(taxa), str(sai)], check=True)
        out, _ = sf.read(sai, dtype="float32")
    return out if out.ndim == 1 else out.mean(axis=1)


def _aparar(audio: np.ndarray, taxa: int, limiar: float = 0.01) -> np.ndarray:
    """Remove silêncio do começo e do fim (deixa o ritmo mais frenético)."""
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    ativo = np.where(np.abs(audio) > limiar)[0]
    if len(ativo) == 0:
        return audio
    margem = int(0.03 * taxa)
    return audio[max(0, ativo[0] - margem): ativo[-1] + margem]
