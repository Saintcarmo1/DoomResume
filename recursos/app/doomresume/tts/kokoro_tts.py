"""Kokoro TTS (82M parâmetros), vozes de português do Brasil: pf_dora, pm_alex, pm_santa."""
from __future__ import annotations

import numpy as np

from . import MotorTTS


class KokoroTTS(MotorTTS):
    taxa = 24000

    def __init__(self, voz: str = "pm_alex", velocidade: float = 1.15, dispositivo: str = "cuda", lang: str = "p"):
        from kokoro import KPipeline  # importa só quando usado

        import torch
        if dispositivo == "cuda" and not torch.cuda.is_available():
            dispositivo = "cpu"
        # lang_code 'p' = português do Brasil (fonética pelo espeak-ng embutido no misaki); 'a' inglês
        # americano, 'b' britânico, 'e' espanhol, 'f' francês, 'i' italiano (veja idiomas.py)
        self.pipeline = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M", device=dispositivo)
        self.voz = voz
        self.velocidade = velocidade

    def falar(self, texto: str) -> np.ndarray:
        partes = []
        for resultado in self.pipeline(texto, voice=self.voz, speed=self.velocidade):
            audio = resultado.audio if hasattr(resultado, "audio") else resultado[2]
            if audio is not None:
                partes.append(audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio))
        return np.concatenate(partes).astype(np.float32) if partes else np.zeros(1, np.float32)

    def liberar(self) -> None:
        import torch
        del self.pipeline
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
