"""Fundo de gameplay: sorteia um vídeo da pasta e um trecho dele, e corta para vertical."""
from __future__ import annotations

import json
import random
import subprocess
from pathlib import Path

from ..config import Secao, caminho
from ..modelos import Roteiro
from . import Fundo, ProvedorFundo

EXTENSOES = {".mp4", ".mkv", ".webm", ".mov", ".avi"}


def duracao_midia(arquivo: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                        str(arquivo)], capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


class Gameplay(ProvedorFundo):
    def __init__(self, cfg: Secao, semente: int | None = None):
        self.cfg = cfg
        self.pasta = caminho(cfg.fundo.pasta)
        self.rng = random.Random(semente)
        from ..biblioteca import arquivos
        self.videos = arquivos(cfg, "gameplay", so_ligados=True)  # os desligados na Biblioteca não entram
        if not self.videos:
            raise FileNotFoundError(f"Nenhum vídeo de gameplay em {self.pasta}. "
                                    "Coloque pelo menos um .mp4 lá (Minecraft parkour, Subway Surfers...).")

    def preparar(self, roteiro: Roteiro, duracao: float, pasta_ep: Path) -> Fundo:
        video = self.rng.choice(self.videos)
        total = duracao_midia(video)
        W, H, fps = int(self.cfg.video.largura), int(self.cfg.video.altura), int(self.cfg.video.fps)
        if total > duracao + 2:
            inicio = self.rng.uniform(0, total - duracao - 1)
            entrada = ["-ss", f"{inicio:.2f}", "-t", f"{duracao + 0.5:.2f}", "-i", str(video)]
        else:  # vídeo curto: repete em loop
            entrada = ["-stream_loop", "-1", "-t", f"{duracao + 0.5:.2f}", "-i", str(video)]
        filtro = (f"[{{0}}:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
                  f"crop={W}:{H},setsar=1,fps={fps}[fundo]")
        audio = None
        vol = float(self.cfg.fundo.volume_original)
        if vol > 0:
            filtro += f";[{{0}}:a]volume={vol}[fundo_a]"
            audio = "fundo_a"
        trecho = f"a partir de {entrada[1]}s" if entrada[0] == "-ss" else "em loop desde o começo"
        (pasta_ep / "fundo.txt").write_text(f"{video.name} {trecho}\n", encoding="utf-8")
        return Fundo(entradas=[entrada], filtro=filtro, audio=audio)
