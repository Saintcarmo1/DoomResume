"""Carrega o config.yaml e dá acesso por atributo (cfg.roteiro.modelo)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

RAIZ = Path(__file__).resolve().parent.parent


class Secao(dict):
    """Dicionário que também aceita acesso por atributo."""

    def __getattr__(self, nome: str) -> Any:
        try:
            valor = self[nome]
        except KeyError as e:
            raise AttributeError(f"config sem a chave '{nome}'") from e
        return Secao(valor) if isinstance(valor, dict) else valor

    def __setattr__(self, nome: str, valor: Any) -> None:
        self[nome] = valor


def _mesclar(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _mesclar(out[k], v)
        else:
            out[k] = v
    return out


def carregar(caminho: str | Path | None = None, sobrescrever: dict | None = None) -> Secao:
    padrao = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    if caminho and Path(caminho).resolve() != (RAIZ / "config.yaml").resolve():
        padrao = _mesclar(padrao, yaml.safe_load(Path(caminho).read_text(encoding="utf-8")) or {})
    if sobrescrever:
        padrao = _mesclar(padrao, sobrescrever)
    return Secao(padrao)


def caminho(p: str | Path) -> Path:
    """Caminhos relativos do config são relativos à raiz do projeto."""
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p
