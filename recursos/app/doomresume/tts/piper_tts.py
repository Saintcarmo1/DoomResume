"""Piper TTS: voz leve que roda só na CPU. Baixe a voz pt_BR (ex.: faber-medium) em recursos/modelos/piper/."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from ..config import caminho
from . import MotorTTS


class PiperTTS(MotorTTS):
    def __init__(self, modelo: str, velocidade: float = 1.15):
        self.modelo = caminho(modelo)
        if not self.modelo.exists():
            raise FileNotFoundError(f"Voz do Piper não encontrada em {self.modelo}")
        self.escala = 1.0 / max(velocidade, 0.1)  # length_scale menor = mais rápido
        self.taxa = 22050

    def falar(self, texto: str) -> np.ndarray:
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp) / "fala.wav"
            subprocess.run([sys.executable, "-m", "piper", "-m", str(self.modelo), "-f", str(saida),
                            "--length-scale", f"{self.escala:.3f}"],
                           input=texto.encode("utf-8"), check=True, capture_output=True)
            audio, self.taxa = sf.read(saida, dtype="float32")
        return audio if audio.ndim == 1 else audio.mean(axis=1)
