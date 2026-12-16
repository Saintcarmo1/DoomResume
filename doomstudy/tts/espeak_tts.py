"""espeak-ng: voz robótica, sem IA. Serve para testar o pipeline sem baixar modelos."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from . import MotorTTS


class EspeakTTS(MotorTTS):
    def __init__(self, velocidade: float = 1.15):
        self.exe = shutil.which("espeak-ng") or shutil.which("espeak")
        if not self.exe:
            raise FileNotFoundError("espeak-ng não instalado")
        self.ppm = int(175 * velocidade)
        self.taxa = 22050

    def falar(self, texto: str) -> np.ndarray:
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp) / "fala.wav"
            subprocess.run([self.exe, "-v", "pt-br", "-s", str(self.ppm), "-w", str(saida), texto],
                           check=True, capture_output=True)
            audio, self.taxa = sf.read(saida, dtype="float32")
        return audio if audio.ndim == 1 else audio.mean(axis=1)
