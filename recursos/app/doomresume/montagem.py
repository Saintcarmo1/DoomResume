"""Monta o vídeo final com FFmpeg: fundo + imagens/memes + legendas + narração + música."""
from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from .alinhamento import normalizar
from .config import APP, Secao, caminho
from .modelos import Roteiro
from .visuals import Fundo

EXT_IMG = {".png", ".jpg", ".jpeg", ".webp"}
EXT_AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}


@lru_cache(maxsize=1)
def _encoders() -> str:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    return r.stdout


def _nvenc_funciona() -> bool:
    if "h264_nvenc" not in _encoders():
        return False
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.1",
                        "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True)
    return r.returncode == 0


def args_encoder(cfg: Secao) -> list[str]:
    enc, q = cfg.video.encoder, str(cfg.video.qualidade)
    if enc == "auto":
        enc = "h264_nvenc" if _nvenc_funciona() else "libx264"
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", q, "-b:v", "0"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", q]


def achar_imagem(chave: str, pasta: Path) -> Path | None:
    """Uma imagem de recursos/imagens para a palavra-chave (sorteada se houver várias)."""
    escolha = imagens_da_chave(chave, pasta)
    return random.choice(escolha) if escolha else None


def imagens_da_chave(chave: str, pasta: Path) -> list[Path]:
    """Todas as imagens que servem para a palavra-chave, da que casa melhor para a pior."""
    chave = normalizar(chave)
    if not chave or not pasta.exists():
        return []
    candidatas = sorted(p for p in pasta.iterdir() if p.suffix.lower() in EXT_IMG)
    # "chocado.png", "chocado_2.png", "chocado 3.jpg": todas valem para "chocado" (o vídeo sorteia)
    exatas = [p for p in candidatas if normalizar(p.stem) == chave
              or normalizar(re.sub(r"[\s_\-]+\d+$", "", p.stem)) == chave]
    # "chocado_2.png", "gato chocado.jpg": a chave é uma das palavras do nome do arquivo
    por_palavra = [p for p in candidatas if chave in _palavras(p.stem)]
    # pedaço do nome só vale com 4+ letras (senão "ok.png" aparecia em "rocket", "a.png" em tudo)
    parciais = [p for p in candidatas
                if min(len(chave), len(normalizar(p.stem))) >= 4
                and (chave in normalizar(p.stem) or normalizar(p.stem) in chave)]
    return exatas or por_palavra or parciais


def _palavras(nome: str) -> set[str]:
    return {normalizar(w) for w in re.split(r"[\s_\-.]+", nome) if normalizar(w)}


def montar(roteiro: Roteiro, fundo: Fundo, narracao: Path, legendas: Path, duracao: float,
           cfg: Secao, destino: Path, semente: int | None = None) -> Path:
    rng = random.Random(semente)
    pasta_ep = legendas.parent
    W, H = int(cfg.video.largura), int(cfg.video.altura)

    entradas: list[list[str]] = list(fundo.entradas)
    filtros = [fundo.filtro.format(*range(len(fundo.entradas)))]
    v = "fundo"

    # Imagens/memes que aparecem durante as falas
    if cfg.imagens.ativado:
        from .figuras import arquivo_da_chave, chave_de_figura
        pasta_img = caminho(cfg.imagens.pasta)
        faltando = []
        for k, fala in enumerate(roteiro.falas):
            if not fala.imagem:
                continue
            figura = chave_de_figura(fala.imagem)
            # fig3 = imagem tirada do próprio material (saida/<material>/figuras); o resto vem de recursos/imagens
            img = arquivo_da_chave(fala.imagem, pasta_ep.parent) if figura else achar_imagem(fala.imagem, pasta_img)
            if img is None:
                if not figura:
                    faltando.append(fala.imagem)
                continue
            idx = len(entradas)
            entradas.append(["-loop", "1", "-t", f"{duracao + 0.5:.2f}", "-i", str(img)])
            dur = float(cfg.imagens.get("duracao_figura", 3.5) if figura else cfg.imagens.duracao_max)
            ini = fala.inicio
            fim = min(ini + dur, duracao) if figura else min(fala.fim, ini + dur)
            larg, alt = int(cfg.imagens.largura), int(cfg.imagens.altura_max)
            y = int(H * float(cfg.imagens.altura))
            if figura:  # figura do material: moldura branca, para ler bem em cima do gameplay
                filtros.append(f"[{idx}:v]scale={larg - 28}:{alt - 28}:force_original_aspect_ratio=decrease,"
                               f"pad=iw+28:ih+28:14:14:color=white,format=rgba[img{k}]")
            else:
                filtros.append(f"[{idx}:v]scale={larg}:{alt}:force_original_aspect_ratio=decrease,"
                               f"format=rgba[img{k}]")
            filtros.append(f"[{v}][img{k}]overlay=x=(W-w)/2:y={y}-h/2:"
                           f"enable='between(t,{ini:.2f},{fim:.2f})'[v{k}]")
            v = f"v{k}"
        if faltando:
            (pasta_ep / "imagens_faltando.txt").write_text(
                "Imagens sugeridas pelo roteiro que não existem em recursos/imagens:\n"
                + "\n".join(sorted(set(faltando))) + "\n", encoding="utf-8")

    # Legendas (copiamos a fonte para a pasta do episódio e rodamos o ffmpeg lá dentro,
    # assim o filtro não sofre com barras e "C:" de caminhos do Windows)
    pasta_fontes = pasta_ep / "fontes"
    pasta_fontes.mkdir(exist_ok=True)
    for f in (APP / "fontes").glob("*.ttf"):
        shutil.copy2(f, pasta_fontes / f.name)
    filtros.append(f"[{v}]subtitles={legendas.name}:fontsdir=fontes[vfinal]")

    # Áudio: narração + música baixinha + som do fundo (opcional)
    idx_narr = len(entradas)
    entradas.append(["-i", str(narracao.resolve())])
    mix = [f"[{idx_narr}:a]aresample=48000,aformat=channel_layouts=stereo[narr]"]
    rotulos = ["[narr]"]
    if cfg.musica.ativado:
        from .biblioteca import arquivos
        musicas = arquivos(cfg, "musica", so_ligados=True)  # as desligadas na Biblioteca não entram
        if musicas:
            idx_mus = len(entradas)
            entradas.append(["-stream_loop", "-1", "-i", str(rng.choice(musicas).resolve())])
            mix.append(f"[{idx_mus}:a]volume={cfg.musica.volume},aresample=48000,"
                       f"aformat=channel_layouts=stereo,afade=t=out:st={max(duracao - 1, 0):.2f}:d=1[mus]")
            rotulos.append("[mus]")
    if fundo.audio:
        mix.append(f"[{fundo.audio}]aresample=48000,aformat=channel_layouts=stereo[fa]")
        rotulos.append("[fa]")
    mix.append(f"{''.join(rotulos)}amix=inputs={len(rotulos)}:duration=first:normalize=0,"
               f"loudnorm=I={cfg.video.volume_lufs}:TP=-1.5:LRA=11,aresample=48000[afinal]")
    filtros += mix

    # Monta num arquivo .parcial e só dá o nome certo no fim: se o app fechar no meio, o vídeo pela
    # metade não conta como pronto (na próxima vez ele é montado de novo).
    parcial = destino.with_name(destino.name + ".parcial")
    from .desempenho import nucleos
    n = nucleos(cfg)  # deixa núcleos livres para você usar o PC enquanto monta
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
           *(["-filter_complex_threads", str(n)] if n else [])]
    for e in entradas:
        cmd += [_absoluto(a) for a in e]
    cmd += ["-filter_complex", ";".join(filtros), "-map", "[vfinal]", "-map", "[afinal]",
            "-t", f"{duracao + 0.3:.2f}", "-r", str(cfg.video.fps), *args_encoder(cfg),
            *(["-threads", str(n)] if n else []),
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-f", "mp4", str(parcial.resolve())]
    (pasta_ep / "ffmpeg_comando.txt").write_text(" ".join(f'"{c}"' if " " in c else c for c in cmd),
                                                encoding="utf-8")
    try:
        subprocess.run(cmd, cwd=pasta_ep, check=True)
        os.replace(parcial, destino)
    finally:
        parcial.unlink(missing_ok=True)
    return destino


def _absoluto(arg: str) -> str:
    p = Path(arg)
    return str(p.resolve()) if p.suffix and p.exists() else arg
