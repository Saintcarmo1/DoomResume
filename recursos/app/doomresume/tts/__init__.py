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
    assinatura: str = ""  # qual voz realmente falou (muda -> a narração guardada é refeita)

    def falar(self, texto: str) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def liberar(self) -> None:
        pass


def assinatura_cfg(cfg: Secao, motor: str | None = None, voz: str | None = None) -> str:
    """Resumo do que define o som da narração: se mudar, a narração guardada é refeita."""
    n = cfg.narracao
    motor = motor or n.motor
    partes = [motor, str(voz or n.voz), f"{float(n.velocidade):.2f}"]
    if motor == "qwen":
        partes += [str(n.get("emocao") or ""), str(n.qwen_modelo), f"{float(n.qwen_temperatura):.2f}"]
    return "|".join(partes)


def usar_assinatura(cfg: Secao, assinatura: str | None) -> None:
    """Põe no cfg a voz com que uma narração guardada foi feita (o contrário de assinatura_cfg).
    Serve para refazer só um pedaço com a mesma voz, mesmo que a voz padrão tenha mudado depois."""
    if not assinatura:
        return
    partes = assinatura.split("|")
    n = cfg["narracao"]
    try:
        n["motor"], n["voz"], n["velocidade"] = partes[0], partes[1], float(partes[2])
        if partes[0] == "qwen" and len(partes) >= 6:
            n["emocao"], n["qwen_modelo"], n["qwen_temperatura"] = partes[3], partes[4], float(partes[5])
    except (IndexError, ValueError):
        pass


def qwen_pronto(cfg: Secao) -> bool:
    """O Qwen3-TTS está instalado e a voz escolhida existe? (rápido: não importa o torch)"""
    import importlib.util

    from .. import vozes
    try:
        return (importlib.util.find_spec("qwen_tts") is not None
                and any(v.nome == cfg.narracao.voz for v in vozes.listar()))
    except Exception:  # noqa: BLE001
        return False


def precisa_renarrar(cfg: Secao, guardada: str | None) -> bool:
    """A narração guardada foi feita com outra voz/velocidade/emoção do que a pedida agora?"""
    if not guardada:  # narração de antes desta verificação existir: fica como está
        return False
    pedida = assinatura_cfg(cfg)
    if guardada == pedida:
        return False
    # Foi feita com a voz reserva porque o Qwen3-TTS não estava pronto: só refaz quando ele ficar pronto
    # (senão refaria com a mesma voz reserva toda vez).
    if cfg.narracao.motor == "qwen" and guardada.startswith("kokoro|") and not qwen_pronto(cfg):
        reserva = assinatura_cfg(cfg, "kokoro", cfg.narracao.get("voz_reserva") or "pm_alex")
        return guardada != reserva
    return True


def criar_motor(cfg: Secao, log=print) -> MotorTTS:
    n = cfg.narracao
    if n.motor == "qwen":
        from .. import vozes
        problema = None
        try:
            import qwen_tts  # noqa: F401
        except ImportError:
            problema = "o Qwen3-TTS ainda não está instalado"
        except Exception as e:  # noqa: BLE001 - torch/sox/onnxruntime quebrados também caem aqui
            problema = f"o Qwen3-TTS não abriu ({e.__class__.__name__}: {str(e)[:200]})"
        if problema is None and not any(v.nome == n.voz for v in vozes.listar()):
            problema = f"a voz '{n.voz}' ainda não foi criada (página Vozes da interface)"
        if problema is None:
            from .qwen_tts import QwenTTS
            ref = vozes.referencia_com_emocao(vozes.obter(n.voz), n.get("emocao") or "", cfg, log=log)
            motor = QwenTTS(n.voz, n.qwen_modelo, n.dispositivo, float(n.qwen_temperatura), referencia=ref)
            motor.velocidade_externa = float(n.velocidade)
            motor.log = log
            motor.assinatura = assinatura_cfg(cfg)
            return motor
        reserva = n.get("voz_reserva") or "pm_alex"
        log(f"AVISO: {problema}. Narrando com a voz reserva do Kokoro ({reserva}).")
        from .kokoro_tts import KokoroTTS
        motor = KokoroTTS(reserva, n.velocidade, n.dispositivo)
        motor.assinatura = assinatura_cfg(cfg, "kokoro", reserva)
        return motor
    if n.motor == "kokoro":
        from .kokoro_tts import KokoroTTS
        motor = KokoroTTS(n.voz, n.velocidade, n.dispositivo)
    elif n.motor == "piper":
        from .piper_tts import PiperTTS
        motor = PiperTTS(n.piper_modelo, n.velocidade)
    elif n.motor == "espeak":
        from .espeak_tts import EspeakTTS
        motor = EspeakTTS(n.velocidade)
    else:
        raise ValueError(f"Motor de narração desconhecido: {n.motor}")
    motor.assinatura = assinatura_cfg(cfg)
    return motor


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
