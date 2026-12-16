"""Legenda do post (TikTok, Reels, Shorts) e exportação dos vídeos prontos para postar.

A legenda sai na hora, sem IA: título, gancho (a primeira fala), chamada para a próxima parte e
hashtags do assunto + as fixas do config (postar.hashtags). O usuário edita e ela fica salva em
saida/<material>/epXX/post.txt. Exportar copia vídeo, legenda e capa para saida/<material>/postar/.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

LIMITE = 2200  # limite de caracteres da legenda no Instagram (o TikTok aceita mais)
PALAVRAS_VAZIAS = {
    "para", "pelo", "pela", "com", "sem", "sobre", "entre", "como", "que", "dos", "das", "nos", "nas", "uma", "uns",
    "umas", "mais", "menos", "muito", "tudo", "todo", "toda", "isso", "esse", "essa", "este", "esta", "aqui", "voce",
    "parte", "sofrimento", "facil", "rapido", "resumo", "guia", "basico", "basicos", "explicado", "explicada", "minuto",
}


def _sem_acento(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt)
    return "".join(c for c in txt if not unicodedata.combining(c))


def _ler(arq: Path, padrao=None):
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def hashtags_do_assunto(*textos: str, maximo: int = 3) -> list[str]:
    """As palavras mais marcantes do título (sem acento, sem palavras vazias) viram hashtags."""
    tags: list[str] = []
    for texto in textos:
        for palavra in re.findall(r"[a-z0-9]+", _sem_acento(texto or "").lower()):
            if len(palavra) >= 4 and palavra not in PALAVRAS_VAZIAS and f"#{palavra}" not in tags:
                tags.append(f"#{palavra}")
            if len(tags) >= maximo:
                return tags
    return tags


def legenda_padrao(pasta: Path, n: int, fixas: str = "") -> str:
    plano = _ler(pasta / "plano.json", {}) or {}
    rot = _ler(pasta / "roteiros" / f"ep{n:02d}.json", {}) or {}
    eps = plano.get("episodios") or []
    total = int(rot.get("total") or len(eps) or 1)
    titulo = (rot.get("titulo") or (eps[n - 1].get("titulo") if 0 < n <= len(eps) else "") or "").strip()
    serie = (plano.get("titulo_serie") or pasta.name).strip()
    falas = rot.get("falas") or []
    gancho = (falas[0].get("texto", "") if falas else "").strip()
    if len(gancho) > 160:
        gancho = gancho[:157].rsplit(" ", 1)[0] + "…"

    linhas = [f"{titulo} 🧠" if titulo else f"{serie} 🧠"]
    if total > 1:
        linhas[0] += f" (Parte {n}/{total})"
    if gancho:
        linhas += ["", gancho]
    linhas.append("")
    if total > 1 and n < total:
        prox = (_ler(pasta / "roteiros" / f"ep{n + 1:02d}.json", {}) or {}).get("titulo") or \
            (eps[n].get("titulo") if n < len(eps) else "")
        linhas.append(f"👉 Parte {n + 1}: {prox}" if prox else f"👉 Segue para ver a parte {n + 1}!")
    elif total > 1:
        linhas.append(f"✅ Fim da série \"{serie}\". As outras partes estão no perfil!")
    else:
        linhas.append("Salva para revisar antes da prova! 📌")
    tags = hashtags_do_assunto(serie, titulo)
    fixas_lista = [t if t.startswith("#") else f"#{t}" for t in (fixas or "").split()]
    tags += [t for t in fixas_lista if t.lower() not in {x.lower() for x in tags}]
    linhas += ["", " ".join(tags)]
    return "\n".join(linhas).strip()[:LIMITE]


def arquivo_legenda(pasta: Path, n: int) -> Path:
    return pasta / f"ep{n:02d}" / "post.txt"


def ler_legenda(pasta: Path, n: int, fixas: str = "") -> tuple[str, bool]:
    """(texto, editada). Se o usuário nunca editou, gera a padrão."""
    arq = arquivo_legenda(pasta, n)
    if arq.exists():
        return arq.read_text(encoding="utf-8"), True
    return legenda_padrao(pasta, n, fixas), False


def salvar_legenda(pasta: Path, n: int, texto: str) -> None:
    arq = arquivo_legenda(pasta, n)
    texto = (texto or "").strip()[:LIMITE]
    if not texto:
        arq.unlink(missing_ok=True)  # vazio = volta para a padrão
        return
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto, encoding="utf-8")


def exportar(pasta: Path, episodios: list[int] | None, fixas: str = "") -> tuple[Path, int]:
    """Copia para pasta/postar: 'NN - titulo.mp4', a legenda em .txt e a capa em .jpg."""
    destino = pasta / "postar"
    destino.mkdir(parents=True, exist_ok=True)
    feitos = 0
    for video in sorted((pasta / "videos").glob("[0-9][0-9] - *.mp4")):
        n = int(video.name[:2])
        if episodios and n not in episodios:
            continue
        alvo = destino / video.name
        if not alvo.exists() or alvo.stat().st_mtime < video.stat().st_mtime or alvo.stat().st_size != video.stat().st_size:
            for velho in destino.glob(f"{n:02d} - *"):  # título mudou: tira o export antigo dessa parte
                velho.unlink(missing_ok=True)
            shutil.copy2(video, alvo)
        alvo.with_suffix(".txt").write_text(ler_legenda(pasta, n, fixas)[0] + "\n", encoding="utf-8")
        capa = alvo.with_suffix(".jpg")
        if not capa.exists() or capa.stat().st_mtime < alvo.stat().st_mtime:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3", "-i", str(video), "-frames:v", "1", "-q:v", "3",
                            str(capa)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        feitos += 1
    return destino, feitos
