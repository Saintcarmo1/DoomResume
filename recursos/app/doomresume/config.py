"""Carrega o config.yaml e dá acesso por atributo (cfg.roteiro.modelo)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

# Layout da pasta do programa:
#   <RAIZ>/DoomResume.exe, <RAIZ>/saida/, <RAIZ>/recursos/ (config, vozes, gameplay, modelos...)
#   e o código em <RAIZ>/recursos/app/.
APP = Path(__file__).resolve().parent.parent   # recursos/app: código, prompts e fontes
RECURSOS = APP.parent                           # recursos: config.yaml e os seus arquivos
RAIZ = RECURSOS.parent                          # pasta do programa (a do DoomResume.exe)
PADRAO = APP / "config_padrao.yaml"             # todas as opções, com explicação (vem nas atualizações)
CONFIG = RECURSOS / "config.yaml"               # só o que você mudou (fica no seu PC, nunca é sobrescrito)

MODELO_CONFIG = """\
# Suas configurações do DoomResume.
# Coloque aqui só o que quiser mudar. Todas as opções, com explicação, estão em
# recursos/app/config_padrao.yaml: copie a linha para cá (com a seção) e troque o valor.
# Este arquivo é seu: as atualizações nunca mexem nele. Exemplo:
#
# roteiro:
#   modelo: qwen3.5:9b
# narracao:
#   voz: narrador_animado
"""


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


def _ler(arq: Path) -> dict:
    return yaml.safe_load(arq.read_text(encoding="utf-8")) or {}


def carregar(caminho: str | Path | None = None, sobrescrever: dict | None = None) -> Secao:
    """Padrão do programa, por cima o config.yaml do usuário, depois `caminho` e `sobrescrever`."""
    usuario: dict = {}  # tudo que não é o padrão do programa (config.yaml, arquivo extra e a tela)
    if CONFIG.exists():
        usuario = _mesclar(usuario, _ler(CONFIG))
    else:
        try:
            CONFIG.write_text(MODELO_CONFIG, encoding="utf-8")
        except OSError:
            pass
    if caminho and Path(caminho).resolve() not in (CONFIG.resolve(), PADRAO.resolve()):
        usuario = _mesclar(usuario, _ler(Path(caminho)))
    if sobrescrever:
        usuario = _mesclar(usuario, sobrescrever)
    cfg = _mesclar(_ler(PADRAO), usuario)
    from .desempenho import aplicar_placa
    aplicar_placa(cfg, usuario)  # modelos menores em placas de 8 e 6 GB
    return Secao(cfg)


def caminho(p: str | Path) -> Path:
    """Caminhos relativos do config são relativos à pasta do programa (a do DoomResume.exe)."""
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p
