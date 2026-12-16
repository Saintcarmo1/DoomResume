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
from ..idiomas import IDIOMAS
from . import MotorTTS

IDIOMA = "Portuguese"
SOTAQUE_BR = IDIOMAS["pt-BR"]["sotaque"]  # o padrão (cada idioma tem o seu em idiomas.py)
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


def duracao_esperada(texto: str) -> float:
    """Segundos que uma fala com esse texto costuma durar no Qwen3-TTS (antes da aceleração)."""
    return max(0.8, len(texto.split()) / 2.6)


def estranheza(segundos: float, esperado: float) -> float:
    """0 = duração normal para o texto; quanto maior, mais suspeita (embalou ou cortou a frase)."""
    if segundos > esperado * 2.2 + 2:
        return segundos / (esperado * 2.2 + 2)
    if segundos < esperado * 0.35:
        return esperado * 0.35 / max(segundos, 0.05)
    return 0.0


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
        self.log = print  # criar_motor troca pelo registro da tela

    def outra_voz(self, voz) -> "QwenTTS":
        """Outra voz usando o MESMO modelo carregado (modo diálogo). Liberar a cópia não descarrega nada."""
        import copy
        b = copy.copy(self)
        audio, sr = sf.read(voz.arquivo, dtype="float32")
        texto = voz.texto_referencia
        b.prompt = self.modelo.create_voice_clone_prompt(
            ref_audio=(audio, sr), ref_text=texto or None, x_vector_only_mode=not texto)
        b.liberar = lambda: None
        return b

    def falar(self, texto: str) -> np.ndarray:
        """Narra uma fala. O modelo às vezes "embala" (continua balbuciando até o limite, ~2 min de
        lixo numa frase de 4 s) ou corta a frase no começo: aqui a duração é conferida com o tamanho
        do texto e, se ficar fora do normal, a fala é gerada de novo (até 3 vezes, fica a melhor)."""
        esperado = duracao_esperada(texto)
        limite_tokens = int(12 * (esperado * 2.5 + 4))  # o modelo gera 12 "tokens" por segundo de áudio
        melhor, nota_melhor = None, None
        for tentativa in range(3):
            wavs, sr = self.modelo.generate_voice_clone(
                text=texto, language=getattr(self, "lingua", IDIOMA), voice_clone_prompt=self.prompt,
                temperature=self.temperatura, max_new_tokens=limite_tokens)
            audio = _para_taxa(wavs[0], sr, self.taxa)
            nota = estranheza(len(audio) / self.taxa, esperado)
            if melhor is None or nota < nota_melhor:
                melhor, nota_melhor = audio, nota
            if nota == 0:
                break
            self.log(f"  fala com duração estranha ({len(audio) / self.taxa:.1f}s, esperado ~{esperado:.1f}s), "
                     f"gerando de novo: {texto[:60]}")
        return melhor

    def falar_lote(self, textos: list[str]) -> list[np.ndarray]:
        """Várias falas de uma vez (a GPU gera o lote em paralelo: bem mais rápido que uma por uma).
        As que saírem com duração estranha são refeitas sozinhas, como em `falar`."""
        tam = max(1, int(getattr(self, "lote", 1) or 1))
        if tam == 1 or len(textos) < 2:
            return [self.falar(t) for t in textos]
        saida: list[np.ndarray] = []
        for i in range(0, len(textos), tam):
            grupo = textos[i:i + tam]
            esperados = [duracao_esperada(t) for t in grupo]
            limite = int(12 * (max(esperados) * 2.5 + 4))
            try:
                wavs, sr = self.modelo.generate_voice_clone(
                    text=grupo, language=[getattr(self, "lingua", IDIOMA)] * len(grupo),
                    voice_clone_prompt=self.prompt, temperature=self.temperatura, max_new_tokens=limite)
            except Exception as e:  # falta de memória no lote: segue uma por uma
                self.log(f"  lote de {len(grupo)} falas não coube ({e.__class__.__name__}); narrando uma por uma.")
                _liberar_gpu()
                self.lote = 1
                return saida + [self.falar(t) for t in textos[i:]]
            for texto, wav, esperado in zip(grupo, wavs, esperados):
                audio = _para_taxa(wav, sr, self.taxa)
                if estranheza(len(audio) / self.taxa, esperado) > 0:
                    self.log(f"  fala com duração estranha ({len(audio) / self.taxa:.1f}s, esperado ~{esperado:.1f}s), "
                             f"gerando de novo: {texto[:60]}")
                    audio = self.falar(texto)
                saida.append(audio)
        return saida

    def liberar(self) -> None:
        del self.modelo
        _liberar_gpu()


class ProjetistaQwen:
    """Cria a referência de uma voz a partir de uma descrição (modelo VoiceDesign)."""

    def __init__(self, modelo: str = DESIGN, dispositivo: str = "cuda"):
        self.modelo = _carregar(modelo, dispositivo)

    def projetar(self, texto: str, instrucao: str, idioma: str | None = None) -> tuple[np.ndarray, int]:
        # "Portuguese" sozinho costuma sair com sotaque de Portugal: toda voz criada aqui leva o
        # sotaque do idioma escrito na descrição (o clone depois copia o sotaque da referência).
        from ..idiomas import IDIOMAS, info
        sotaque = info(idioma)["sotaque"]
        if not any(i["sotaque"] in instrucao for i in IDIOMAS.values()):
            instrucao = f"{instrucao.rstrip('. ')}. {sotaque}"
        wavs, sr = self.modelo.generate_voice_design(text=texto, instruct=instrucao, language=info(idioma)["tts"])
        return np.asarray(wavs[0], dtype=np.float32).reshape(-1), int(sr)

    def liberar(self) -> None:
        del self.modelo
        _liberar_gpu()
