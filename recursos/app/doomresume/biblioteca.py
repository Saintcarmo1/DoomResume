"""Biblioteca de gameplay, músicas e imagens (página Biblioteca).

Os arquivos continuam nas pastas de sempre (recursos/gameplay, recursos/musica, recursos/imagens).
Aqui ficam só: quais estão desligados (não entram no sorteio), as miniaturas dos vídeos e a duração.
  - recursos/biblioteca.json  -> {"desligados": {"gameplay": [...], "musica": [...]}}
  - <pasta do gameplay>/.miniaturas/<nome>.jpg
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .config import RECURSOS, Secao, caminho

ARQ = RECURSOS / "biblioteca.json"
TIPOS = {
    "gameplay": {".mp4", ".mkv", ".webm", ".mov", ".avi"},
    "musica": {".mp3", ".wav", ".ogg", ".m4a", ".flac"},
    "imagens": {".png", ".jpg", ".jpeg", ".webp"},
}


def pasta(cfg: Secao, tipo: str) -> Path:
    return caminho({"gameplay": cfg.fundo.pasta, "musica": cfg.musica.pasta, "imagens": cfg.imagens.pasta}[tipo])


def _ler() -> dict:
    try:
        return json.loads(ARQ.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def desligados(tipo: str) -> set[str]:
    return set((_ler().get("desligados") or {}).get(tipo) or [])


def ligar(tipo: str, nome: str, ligado: bool) -> None:
    dados = _ler()
    d = dados.setdefault("desligados", {})
    nomes = set(d.get(tipo) or [])
    (nomes.discard if ligado else nomes.add)(nome)
    d[tipo] = sorted(nomes)
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def arquivos(cfg: Secao, tipo: str, so_ligados: bool = False) -> list[Path]:
    """Os arquivos da pasta; com so_ligados, só os que podem ser sorteados (se todos estiverem
    desligados, usa todos: melhor um vídeo com qualquer gameplay do que um erro)."""
    p = pasta(cfg, tipo)
    todos = sorted(a for a in p.glob("*") if a.is_file() and a.suffix.lower() in TIPOS[tipo]) if p.is_dir() else []
    if not so_ligados:
        return todos
    fora = desligados(tipo)
    return [a for a in todos if a.name not in fora] or todos


def duracao(arq: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(arq)],
                           capture_output=True, text=True, timeout=20)
        return round(float(json.loads(r.stdout)["format"]["duration"]), 1)
    except Exception:  # noqa: BLE001 - arquivo estranho: só não mostra a duração
        return None


def miniatura(arq: Path) -> Path | None:
    """Um quadro do meio do vídeo, guardado em .miniaturas/ (refeito se o vídeo mudar)."""
    destino = arq.parent / ".miniaturas" / f"{arq.name}.jpg"
    if destino.exists() and destino.stat().st_mtime >= arq.stat().st_mtime:
        return destino
    destino.parent.mkdir(exist_ok=True)
    meio = (duracao(arq) or 2) * 0.3
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{meio:.1f}", "-i", str(arq), "-frames:v", "1",
                    "-vf", "scale=360:-2", str(destino)], capture_output=True, timeout=60)
    return destino if destino.exists() else None


def listar(cfg: Secao, tipo: str) -> list[dict]:
    fora = desligados(tipo)
    out = []
    for a in arquivos(cfg, tipo):
        item = {"nome": a.name, "ligado": a.name not in fora, "tamanho_mb": round(a.stat().st_size / 1e6, 1)}
        if tipo != "imagens":
            item["duracao"] = _duracao_guardada(a)
        out.append(item)
    return out


_DURACOES: dict[tuple[str, float], float | None] = {}


def _duracao_guardada(a: Path) -> float | None:
    chave = (str(a), a.stat().st_mtime)
    if chave not in _DURACOES:
        _DURACOES[chave] = duracao(a)
    return _DURACOES[chave]


def nome_livre(p: Path, nome: str) -> Path:
    destino = p / Path(nome).name
    base, ext, n = destino.stem, destino.suffix, 2
    while destino.exists():
        destino, n = p / f"{base} ({n}){ext}", n + 1
    return destino


def apagar(cfg: Secao, tipo: str, nome: str) -> None:
    p = pasta(cfg, tipo).resolve()
    alvo = (p / nome).resolve()
    if alvo.parent != p or not alvo.is_file():
        raise FileNotFoundError(nome)
    alvo.unlink()
    (p / ".miniaturas" / f"{nome}.jpg").unlink(missing_ok=True)
    ligar(tipo, nome, True)  # tira da lista de desligados
