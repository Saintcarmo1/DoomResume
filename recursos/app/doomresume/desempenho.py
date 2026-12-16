"""Gerar sem travar o PC: prioridade do processo, quantos núcleos o FFmpeg e o Whisper usam e
memória da placa de vídeo (VRAM) antes de carregar cada modelo.

Modos (config `desempenho.modo`, ou "Uso do PC enquanto gera" nas Opções avançadas):
  leve        : prioridade baixa e só um terço dos núcleos; dá para usar o PC normalmente (mais lento)
  equilibrado : prioridade abaixo do normal e sobram 2 núcleos (padrão)
  maximo      : tudo para o DoomResume (mais rápido; o PC fica pesado)

Placa de vídeo (config `desempenho.placa`, ou "Placa de vídeo" nas Opções avançadas): auto, 24, 12, 8, 6, 3
ou personalizado.
Cada perfil troca os modelos padrão por outros que cabem na memória da placa (veja PLACAS). O que você
mesmo escreveu no recursos/config.yaml nunca é trocado.
"""
from __future__ import annotations

import os
import subprocess
import sys
from contextlib import contextmanager

MODOS = ("leve", "equilibrado", "maximo")

# O que muda em cada placa. Os modelos rodam um de cada vez (o de texto sai da placa antes da voz),
# então cada um só precisa caber sozinho.
PLACAS = {
    24: {"nome": "24 GB ou mais", "vram_voz": 5.0, "trocar": {
        ("roteiro", "modelo"): "gemma4:26b",               # ~17 GB; o melhor que cabe em 24 GB
        ("roteiro", "modelo_visao"): "gemma4:26b",
        ("roteiro", "contexto"): 16384,
        ("narracao", "lote"): 8,                           # narra 8 falas de uma vez
    }},
    12: {"nome": "12 GB", "vram_voz": 5.0, "trocar": {}},
    8: {"nome": "8 GB", "vram_voz": 5.0, "trocar": {
        ("roteiro", "modelo"): "gemma4:e4b-it-qat",        # ~6 GB; também lê fotos
        ("roteiro", "modelo_visao"): "gemma4:e4b-it-qat",
        ("narracao", "lote"): 3,
    }},
    6: {"nome": "6 GB", "vram_voz": 3.0, "trocar": {
        ("roteiro", "modelo"): "gemma4:e4b-it-qat",        # parte fica na memória do PC: um pouco mais lento
        ("roteiro", "modelo_visao"): "gemma4:e4b-it-qat",
        ("roteiro", "contexto"): 6144,
        ("narracao", "qwen_modelo"): "Qwen/Qwen3-TTS-12Hz-0.6B-Base",   # narra com a versão menor
        ("narracao", "lote"): 2,
    }},
    3: {"nome": "3 a 4 GB", "vram_voz": 2.0, "trocar": {
        ("roteiro", "modelo"): "gemma4:e2b-it-qat",        # o menor Gemma 4; roteiros mais simples
        ("roteiro", "modelo_visao"): "gemma4:e2b-it-qat",
        ("roteiro", "contexto"): 4096,
        ("narracao", "qwen_modelo"): "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        ("narracao", "design_dispositivo"): "cpu",         # criar vozes não cabe na placa: vai no processador (lento, uma vez só)
        ("narracao", "lote"): 1,                           # uma fala por vez
    }},
}
# "personalizado": nada é trocado; vale o que estiver no config.yaml (o instalador escreve lá)
_vram_total: list = []


def vram_total_gb() -> float | None:
    """Memória total da placa NVIDIA em GB (None sem placa NVIDIA). Lida uma vez só."""
    if not _vram_total:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=4,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            _vram_total.append(float(out.stdout.strip().splitlines()[0]) / 1024)
        except Exception:  # noqa: BLE001 - sem placa NVIDIA, sem nvidia-smi
            _vram_total.append(None)
    return _vram_total[0]


def placa_para(gb: float | None) -> int:
    """Qual perfil serve para uma placa com essa memória (sem placa NVIDIA fica o padrão)."""
    if gb is None:
        return 12
    for minimo, perfil in ((20, 24), (11, 12), (7.5, 8), (5.5, 6)):
        if gb >= minimo:
            return perfil
    return 3


def placa(cfg) -> int | str:
    """O perfil escolhido (24, 12, 8, 6, 3 ou "personalizado"); "auto" olha a memória da placa."""
    try:
        v = (cfg.get("desempenho") or {}).get("placa", "auto")
    except Exception:  # noqa: BLE001
        v = "auto"
    if v == "personalizado":
        return v
    try:
        if int(v) in PLACAS:
            return int(v)
    except (TypeError, ValueError):
        pass
    return placa_para(vram_total_gb())


def aplicar_placa(cfg: dict, usuario: dict) -> None:
    """Troca os modelos padrão pelos do perfil da placa. `usuario` é o que veio do config.yaml e da
    tela: essas escolhas ficam como estão."""
    gb = placa(cfg)
    for (secao, chave), valor in (PLACAS[gb]["trocar"] if gb in PLACAS else {}).items():
        if chave in (usuario.get(secao) or {}):
            continue
        cfg.setdefault(secao, {})[chave] = valor
    cfg.setdefault("desempenho", {})["placa_aplicada"] = gb


def vram_voz(cfg) -> float:
    try:
        return PLACAS[(cfg.get("desempenho") or {}).get("placa_aplicada") or placa(cfg)]["vram_voz"]
    except KeyError:  # personalizado: o modelo de voz 0.6B precisa de menos
        return 3.0 if "0.6B" in str((cfg.get("narracao") or {}).get("qwen_modelo")) else 5.0
# classes de prioridade do Windows
_NORMAL, _ABAIXO, _OCIOSA = 0x20, 0x4000, 0x40


def modo(cfg) -> str:
    try:
        m = (cfg.get("desempenho") or {}).get("modo")
    except Exception:  # noqa: BLE001
        m = None
    return m if m in MODOS else "equilibrado"


def nucleos(cfg) -> int:
    """Quantas threads o FFmpeg e o Whisper podem usar (0 = todas)."""
    total = os.cpu_count() or 4
    m = modo(cfg)
    if m == "maximo":
        return 0
    if m == "leve":
        return max(2, total // 3)
    return max(2, total - 2)


def _prioridade(classe: int) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), classe)
    except Exception:  # noqa: BLE001 - só conforto, nunca derruba o trabalho
        pass


@contextmanager
def prioridade(cfg):
    """Durante um trabalho o DoomResume (e o FFmpeg, que herda) roda com prioridade menor que os
    seus programas: o PC continua respondendo. No fim volta ao normal."""
    m = modo(cfg)
    if m != "maximo":
        _prioridade(_OCIOSA if m == "leve" else _ABAIXO)
    try:
        yield
    finally:
        if m != "maximo":
            _prioridade(_NORMAL)


def vram_livre_gb() -> float | None:
    """Memória livre da placa de vídeo em GB (None se não der para saber)."""
    try:
        import torch
        if torch.cuda.is_available():
            livre, _ = torch.cuda.mem_get_info()
            return livre / 1024 ** 3
    except Exception:  # noqa: BLE001
        pass
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return float(out.stdout.strip().splitlines()[0]) / 1024
    except Exception:  # noqa: BLE001
        return None


def garantir_vram(cfg, necessario_gb: float, o_que: str, log=print) -> None:
    """Antes de carregar um modelo na placa: se faltar memória, tira o modelo de texto do Ollama
    (que fica minutos carregado) e avisa se outro programa (jogo, navegador) estiver ocupando."""
    livre = vram_livre_gb()
    if livre is None or livre >= necessario_gb:
        return
    try:
        from .vozes import liberar_llm
        liberar_llm(cfg)
    except Exception:  # noqa: BLE001
        pass
    import time
    time.sleep(2)
    livre2 = vram_livre_gb()
    if livre2 is not None and livre2 < necessario_gb:
        log(f"AVISO: só {livre2:.1f} GB livres na placa de vídeo para {o_que} (precisa de uns {necessario_gb:.0f} GB). "
            "Feche jogos ou programas com vídeo se der erro de memória.")


def salvar_placa_no_config(perfil: str, modelo: str = "", voz: str = "", design_cpu: bool = False,
                           arquivo=None) -> None:
    """Grava a escolha do instalador no recursos/config.yaml (mantendo o resto do que estiver lá).
    perfil: auto, 3, 6, 8, 12, 24 ou personalizado (este com o modelo do Ollama e a voz 1.7B/0.6B)."""
    import yaml

    from .config import CONFIG, MODELO_CONFIG
    arquivo = arquivo or CONFIG
    try:
        dados = yaml.safe_load(arquivo.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        dados = {}
    dados.setdefault("desempenho", {})["placa"] = perfil if perfil in ("auto", "personalizado") else int(perfil)
    if perfil != "personalizado":  # perfil fixo: os modelos vêm dele, não de uma escolha antiga
        for secao, chaves in (("roteiro", ("modelo", "modelo_visao")), ("narracao", ("qwen_modelo", "design_dispositivo"))):
            for k in chaves:
                (dados.get(secao) or {}).pop(k, None)
            if secao in dados and not dados[secao]:
                dados.pop(secao)
    else:
        if modelo:
            dados.setdefault("roteiro", {}).update({"modelo": modelo, "modelo_visao": modelo})
        if voz in ("0.6B", "1.7B"):
            dados.setdefault("narracao", {})["qwen_modelo"] = f"Qwen/Qwen3-TTS-12Hz-{voz}-Base"
        if design_cpu:
            dados.setdefault("narracao", {})["design_dispositivo"] = "cpu"
    texto = yaml.safe_dump(dados, allow_unicode=True, sort_keys=False)
    arquivo.write_text(MODELO_CONFIG + "\n" + texto, encoding="utf-8")


def _main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Perfil da placa de vídeo do DoomResume (usado pelo instalador).")
    ap.add_argument("--placa", default="auto", choices=["auto", "3", "6", "8", "12", "24", "personalizado"])
    ap.add_argument("--modelo", default="", help="personalizado: modelo do Ollama (ex.: qwen3.5:9b)")
    ap.add_argument("--voz", default="", choices=["", "0.6B", "1.7B"], help="personalizado: tamanho da voz")
    ap.add_argument("--design-cpu", action="store_true", help="personalizado: criar vozes no processador")
    ap.add_argument("--mostrar", action="store_true", help="só mostra o perfil que vale agora")
    a = ap.parse_args()
    if not a.mostrar:
        salvar_placa_no_config(a.placa, a.modelo.strip(), a.voz, a.design_cpu)
    from .config import carregar
    c = carregar()
    pa = c.desempenho.get("placa_aplicada")
    print(f"Perfil: {PLACAS[pa]['nome'] if pa in PLACAS else 'personalizado'} | texto: {c.roteiro.modelo} | "
          f"voz: {c.narracao.qwen_modelo.split('/')[-1]}")


if __name__ == "__main__":
    _main()
