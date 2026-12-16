"""Qwen3-TTS (Alibaba, Apache 2.0): voz natural em português, clonagem com poucos segundos
de referência e criação de vozes a partir de uma descrição em texto (VoiceDesign).

- `QwenTTS` (modelo Base) narra com uma voz do banco (`recursos/vozes/<nome>/referencia.wav`).
- `ProjetistaQwen` (modelo VoiceDesign) cria a referência de uma voz nova a partir de uma descrição.
Os modelos são baixados do Hugging Face na primeira vez (uns 4,5 GB cada, ficam em recursos/modelos/).
"""
from __future__ import annotations

import numpy as np
import soundfile as sf

from .. import vozes
from . import MotorTTS

IDIOMA = "Portuguese"
BASE = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
DESIGN = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"


def _carregar(repo: str, dispositivo: str):
    try:
        import torch
        from qwen_tts import Qwen3TTSModel
    except ImportError as e:
        raise ImportError(
            "Motor de vozes (Qwen3-TTS) não instalado. Na página Vozes do DoomResume, clique em "
            "\"Instalar motor de vozes\", ou rode na pasta recursos\\app:  python -m doomresume.instalacao\n"
            "(ou use a voz antiga com --narracao kokoro)") from e
    from ..instalacao import baixar_modelo
    baixar_modelo(repo)  # só na primeira vez; mostra o progresso
    usar_gpu = dispositivo == "cuda" and torch.cuda.is_available()
    return Qwen3TTSModel.from_pretrained(
        repo,
        device_map="cuda:0" if usar_gpu else "cpu",
        dtype=torch.bfloat16 if usar_gpu else torch.float32,
        attn_implementation="sdpa",  # flash-attn é difícil de instalar no Windows; sdpa já é rápido
    )


def _para_taxa(audio: np.ndarray, de: int, para: int) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    if de == para:
        return audio
    n = int(len(audio) * para / de)
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)


def _liberar_gpu() -> None:
    try:
        import gc

        import torch
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


class QwenTTS(MotorTTS):
    taxa = 24000

    def __init__(self, voz: str, modelo: str = BASE, dispositivo: str = "cuda",
                 temperatura: float = 0.8, referencia: tuple | None = None):
        """`referencia` = (arquivo_wav, texto_falado) para usar no lugar da referência padrão
        da voz (ex.: a versão com emoção criada por `vozes.referencia_com_emocao`)."""
        ref = vozes.obter(voz)  # falha cedo, antes de carregar 4 GB de modelo
        arquivo, texto = referencia or (ref.arquivo, ref.texto_referencia)
        self.modelo = _carregar(modelo, dispositivo)
        audio, sr = sf.read(arquivo, dtype="float32")
        self.prompt = self.modelo.create_voice_clone_prompt(
            ref_audio=(audio, sr), ref_text=texto or None, x_vector_only_mode=not texto)
        self.temperatura = temperatura

    def falar(self, texto: str) -> np.ndarray:
        wavs, sr = self.modelo.generate_voice_clone(
            text=texto, language=IDIOMA, voice_clone_prompt=self.prompt,
            temperature=self.temperatura)
        return _para_taxa(wavs[0], sr, self.taxa)

    def liberar(self) -> None:
        del self.modelo
        _liberar_gpu()


class ProjetistaQwen:
    """Cria a referência de uma voz a partir de uma descrição (modelo VoiceDesign)."""

    def __init__(self, modelo: str = DESIGN, dispositivo: str = "cuda"):
        self.modelo = _carregar(modelo, dispositivo)

    def projetar(self, texto: str, instrucao: str) -> tuple[np.ndarray, int]:
        wavs, sr = self.modelo.generate_voice_design(text=texto, instruct=instrucao, language=IDIOMA)
        return np.asarray(wavs[0], dtype=np.float32).reshape(-1), int(sr)

    def liberar(self) -> None:
        del self.modelo
        _liberar_gpu()
