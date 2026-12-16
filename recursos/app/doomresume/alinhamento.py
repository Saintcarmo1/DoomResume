"""Descobre em que momento cada palavra do roteiro é falada.

- whisper: transcreve a narração com faster-whisper (timestamps por palavra) e casa as palavras
  reconhecidas com as do roteiro, para a legenda sair com a grafia certa e no tempo certo;
- proporcional: sem IA, distribui o tempo de cada fala entre as palavras pelo tamanho delas.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from pathlib import Path

from .config import Secao
from .modelos import Palavra, Roteiro


def normalizar(p: str) -> str:
    p = unicodedata.normalize("NFKD", p.lower())
    p = "".join(c for c in p if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", p)


def palavras_do_roteiro(roteiro: Roteiro) -> list[tuple[str, int]]:
    """(palavra, índice da fala) para cada palavra do roteiro."""
    out = []
    for i, fala in enumerate(roteiro.falas):
        out += [(w, i) for w in fala.texto.split() if normalizar(w)]
    return out


def proporcional(roteiro: Roteiro) -> list[Palavra]:
    res: list[Palavra] = []
    for fala in roteiro.falas:
        ws = [w for w in fala.texto.split() if normalizar(w)]
        if not ws:
            continue
        pesos = [len(normalizar(w)) + 2 for w in ws]
        dur = fala.fim - fala.inicio
        t = fala.inicio
        for w, p in zip(ws, pesos):
            d = dur * p / sum(pesos)
            res.append(Palavra(w, t, t + d))
            t += d
    return res


def carregar_16k(arquivo: Path):
    """Lê um wav e devolve float32 mono a 16 kHz, o formato que o Whisper espera."""
    import math

    import numpy as np
    import soundfile as sf

    audio, taxa = sf.read(str(arquivo), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if taxa != 16000:
        try:
            from scipy.signal import resample_poly
            g = math.gcd(taxa, 16000)
            audio = resample_poly(audio, 16000 // g, taxa // g)
        except ImportError:
            n = int(len(audio) * 16000 / taxa)
            audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    return np.ascontiguousarray(audio, dtype=np.float32)


class AlinhadorWhisper:
    def __init__(self, modelo: str = "small", dispositivo: str = "cuda", nucleos: int = 0):
        from faster_whisper import WhisperModel

        tipo = "float16" if dispositivo == "cuda" else "int8"
        try:
            self.modelo = WhisperModel(modelo, device=dispositivo, compute_type=tipo, cpu_threads=nucleos)
        except Exception:  # sem CUDA/cuDNN: cai para CPU
            self.modelo = WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=nucleos)

    def alinhar(self, audio: Path, roteiro: Roteiro) -> list[Palavra]:
        # Passamos o áudio já carregado (16 kHz mono) em vez do caminho do arquivo: assim o
        # faster-whisper não usa o PyAV, que quebra quando a versão instalada não bate com a dele.
        segmentos, _ = self.modelo.transcribe(
            carregar_16k(audio), language=_lingua(roteiro), word_timestamps=True, vad_filter=False,
            initial_prompt=roteiro.texto_completo()[:800])
        reconhecidas = [Palavra(w.word.strip(), w.start, w.end)
                        for s in segmentos for w in (s.words or []) if normalizar(w.word)]
        return casar(roteiro, reconhecidas)


def casar(roteiro: Roteiro, reconhecidas: list[Palavra]) -> list[Palavra]:
    """Usa as palavras do roteiro com os tempos do whisper; o que não casar é interpolado
    dentro da fala, usando o tempo da fala como limite."""
    alvo = palavras_do_roteiro(roteiro)
    if not reconhecidas:
        return proporcional(roteiro)
    a = [normalizar(w) for w, _ in alvo]
    b = [normalizar(p.texto) for p in reconhecidas]
    tempos: list[tuple[float, float] | None] = [None] * len(alvo)
    for bloco in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        for k in range(bloco.size):
            p = reconhecidas[bloco.b + k]
            tempos[bloco.a + k] = (p.inicio, p.fim)

    # Preenche buracos: interpola entre vizinhos conhecidos, limitado à fala
    prop = proporcional(roteiro)
    res = []
    for i, (w, idx_fala) in enumerate(alvo):
        if tempos[i] is not None:
            ini, fim = tempos[i]
        else:
            mesma = [j for j, (_, f) in enumerate(alvo) if f == idx_fala]
            fala = roteiro.falas[idx_fala]
            ant = next((tempos[j][1] for j in range(i - 1, mesma[0] - 1, -1) if tempos[j]), None)
            prox = next((tempos[j][0] for j in range(i + 1, mesma[-1] + 1) if tempos[j]), None)
            ini = ant if ant is not None else fala.inicio
            fim = prox if prox is not None else fala.fim
            if fim <= ini:
                ini, fim = prop[i].inicio, prop[i].fim
            # divide o buraco entre as palavras seguidas sem tempo (dentro da mesma fala)
            j = i
            while j <= mesma[-1] and tempos[j] is None:
                j += 1
            d = (fim - ini) / max(j - i, 1)
            fim = ini + d
            tempos[i] = (ini, fim)
        res.append(Palavra(w, ini, fim))
    # garante ordem crescente
    for k in range(1, len(res)):
        if res[k].inicio < res[k - 1].fim:
            res[k].inicio = res[k - 1].fim
            res[k].fim = max(res[k].fim, res[k].inicio + 0.05)
    return res


def _lingua(roteiro: Roteiro) -> str:
    from .idiomas import info
    return info(getattr(roteiro, "idioma", "") or None)["whisper"]


def transcrever(audio: Path, modelo: str = "small", dispositivo: str = "cpu", lingua: str = "pt") -> str:
    """Transcreve um áudio curto (usado para registrar gravações no banco de vozes)."""
    from faster_whisper import WhisperModel

    tipo = "float16" if dispositivo == "cuda" else "int8"
    m = WhisperModel(modelo, device=dispositivo, compute_type=tipo)
    segmentos, _ = m.transcribe(carregar_16k(audio), language=lingua)
    return " ".join(s.text.strip() for s in segmentos).strip()


def criar_alinhador(cfg: Secao):
    leg = cfg.legendas
    if leg.alinhamento == "whisper":
        try:
            from .desempenho import nucleos
            al = AlinhadorWhisper(leg.whisper_modelo, leg.dispositivo, nucleos(cfg))
            return al.alinhar
        except ImportError:
            print("  faster-whisper não instalado, usando alinhamento proporcional")
    return lambda _audio, roteiro: proporcional(roteiro)
