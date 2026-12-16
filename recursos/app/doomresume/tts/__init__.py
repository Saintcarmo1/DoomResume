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


def cfg_dialogo(cfg: Secao) -> Secao:
    """O cfg da segunda voz do modo diálogo (quem pergunta): outra voz, sem a emoção do perfil."""
    import copy
    c = Secao(copy.deepcopy(dict(cfg)))
    n = c["narracao"]
    n["voz"] = n.get("voz_dialogo") or "narradora_animada"
    n["voz_reserva"] = n.get("voz_reserva_dialogo") or "pf_dora"
    n["emocao"] = ""
    return c


def assinatura_roteiro(motor: "MotorTTS", motor_b: "MotorTTS | None", dialogo: bool) -> str:
    """O que fica guardado em roteiro_tempos.json: a voz principal e, no diálogo, a segunda (|b:...)."""
    return motor.assinatura + (f"|b:{motor_b.assinatura}" if dialogo and motor_b is not None else "")


def precisa_renarrar_roteiro(cfg: Secao, guardada: str | None, dialogo: bool) -> bool:
    if not guardada:
        return False
    base, _, b = guardada.partition("|b:")
    if precisa_renarrar(cfg, base):
        return True
    if not dialogo:
        return bool(b)
    return not b or precisa_renarrar(cfg_dialogo(cfg), b)


def usar_assinatura(cfg: Secao, assinatura: str | None) -> None:
    """Põe no cfg a voz com que uma narração guardada foi feita (o contrário de assinatura_cfg).
    Serve para refazer só um pedaço com a mesma voz, mesmo que a voz padrão tenha mudado depois."""
    if not assinatura:
        return
    assinatura, _, b = assinatura.partition("|b:")
    if b:
        partes_b = b.split("|")
        if len(partes_b) >= 2:
            cfg["narracao"]["voz_dialogo"] = cfg["narracao"]["voz_reserva_dialogo"] = partes_b[1]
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
            from ..idiomas import PADRAO, codigo, info
            no_idioma = "" if codigo(cfg) == PADRAO else f" em {info(cfg)['nome']}"
            problema = f"a voz '{n.voz}' ainda não foi criada{no_idioma} (página Vozes da interface)"
        if problema is None:
            from .qwen_tts import QwenTTS
            ref = vozes.referencia_com_emocao(vozes.obter(n.voz), n.get("emocao") or "", cfg, log=log)
            motor = QwenTTS(n.voz, n.qwen_modelo, n.dispositivo, float(n.qwen_temperatura), referencia=ref)
            from ..idiomas import info
            motor.lingua = info(cfg)["tts"]
            motor.velocidade_externa = float(n.velocidade)
            motor.log = log
            motor.assinatura = assinatura_cfg(cfg)
            motor.lote = int(n.get("lote", 1) or 1)
            return motor
        reserva = n.get("voz_reserva") or "pm_alex"
        log(f"AVISO: {problema}. Narrando com a voz reserva do Kokoro ({reserva}).")
        from .kokoro_tts import KokoroTTS
        motor = KokoroTTS(reserva, n.velocidade, n.dispositivo, n.get("kokoro_lang") or "p")
        motor.assinatura = assinatura_cfg(cfg, "kokoro", reserva)
        return motor
    if n.motor == "kokoro":
        from .kokoro_tts import KokoroTTS
        motor = KokoroTTS(n.voz, n.velocidade, n.dispositivo, n.get("kokoro_lang") or "p")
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


def criar_motor_b(cfg: Secao, motor: MotorTTS, log=print) -> MotorTTS:
    """A segunda voz do diálogo. Com o Qwen3-TTS usa o mesmo modelo já carregado (só outra referência),
    para não ocupar a placa de vídeo duas vezes."""
    cb = cfg_dialogo(cfg)
    if motor.__class__.__name__ == "QwenTTS" and cb.narracao.motor == "qwen" and qwen_pronto(cb):
        from .. import vozes
        b = motor.outra_voz(vozes.obter(cb.narracao.voz))
        b.assinatura = assinatura_cfg(cb)
        return b
    return criar_motor(cb, log)


def fala_com_motor(fala, motor: MotorTTS, motor_b: MotorTTS | None, bruto: np.ndarray | None = None) -> np.ndarray:
    """Áudio de uma fala, com a voz certa (no diálogo, "b" fala com a segunda voz). A velocidade final
    é a do motor principal (aplicada no áudio inteiro): a da segunda voz é acertada aqui.
    `bruto` = o áudio já gerado em lote (então só acerta o resto)."""
    if motor_b is None or fala.quem != "b":
        return _aparar(motor.falar(fala.texto) if bruto is None else bruto, motor.taxa)
    audio = _aparar(motor_b.falar(fala.texto) if bruto is None else bruto, motor_b.taxa)
    if motor_b.taxa != motor.taxa:
        n = int(len(audio) * motor.taxa / motor_b.taxa)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    va = float(getattr(motor, "velocidade_externa", 1.0) or 1.0)
    vb = float(getattr(motor_b, "velocidade_externa", 1.0) or 1.0)
    if abs(vb / va - 1.0) > 0.01:
        audio = acelerar(audio, motor.taxa, vb / va)
    return audio


def _gerar_em_lote(falas, motor: MotorTTS, motor_b: MotorTTS | None) -> dict[int, np.ndarray]:
    """Motores que sabem gerar várias falas juntas (Qwen3-TTS na GPU) fazem isso aqui: índice -> áudio."""
    prontos: dict[int, np.ndarray] = {}
    for m, quais in ((motor, [i for i, f in enumerate(falas) if motor_b is None or f.quem != "b"]),
                     (motor_b, [i for i, f in enumerate(falas) if motor_b is not None and f.quem == "b"])):
        if m is None or not quais or not hasattr(m, "falar_lote") or int(getattr(m, "lote", 1) or 1) < 2:
            continue
        for i, audio in zip(quais, m.falar_lote([falas[i].texto for i in quais])):
            prontos[i] = audio
    return prontos


def narrar_roteiro(motor: MotorTTS, roteiro: Roteiro, destino: Path, pausa: float,
                   motor_b: MotorTTS | None = None, pausa_quiz: float = 3.0) -> float:
    """Gera a narração do roteiro inteiro, preenche inicio/fim de cada fala, retorna a duração.
    Depois da pergunta do quiz fica um silêncio maior (a contagem regressiva aparece na tela)."""
    pedacos = []
    silencio = np.zeros(int(motor.taxa * pausa), dtype=np.float32)
    v = float(getattr(motor, "velocidade_externa", 1.0) or 1.0)
    contagem = np.zeros(int(motor.taxa * pausa_quiz * v), dtype=np.float32)  # depois de acelerar, ~pausa_quiz
    t = 0.0
    prontos = _gerar_em_lote(roteiro.falas, motor, motor_b)
    for i, fala in enumerate(roteiro.falas):
        audio = fala_com_motor(fala, motor, motor_b, prontos.get(i))
        fala.inicio = t
        t += len(audio) / motor.taxa
        fala.fim = t
        espera = contagem if fala.tipo == "quiz_pergunta" else silencio
        pedacos += [audio, espera]
        t += len(espera) / motor.taxa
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
