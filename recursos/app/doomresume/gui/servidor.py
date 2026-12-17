"""Servidor local da interface: uma API pequena (FastAPI) em cima do Pipeline, mais os arquivos da tela.

Tudo roda em 127.0.0.1, nada sai do PC. Só um trabalho (roteiro ou vídeos) roda por vez,
numa thread separada, e a tela acompanha pelo /api/trabalho.
"""
from __future__ import annotations

import dataclasses
import importlib
import json
import os
import tempfile
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, unquote

import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..config import APP, RECURSOS, caminho, carregar as _carregar
from ..modelos import Roteiro
from ..pipeline import Pipeline, invalidar_episodio, slug

WEB = Path(__file__).resolve().parent / "web"
PREFERENCIAS = RECURSOS / "interface.json"  # últimas escolhas feitas na tela (fica fora do git)
# Outro config por cima do config.yaml (usado nos testes; opcional para você também).
CONFIG_EXTRA = os.environ.get("DOOMRESUME_CONFIG") or None


def carregar(extra: dict | None = None):
    placa = ler_preferencias().get("placa")
    if placa and placa != "auto" and not (extra or {}).get("desempenho", {}).get("placa"):
        extra = dict(extra or {})
        extra["desempenho"] = {**(extra.get("desempenho") or {}), "placa": placa}
    return _carregar(CONFIG_EXTRA, extra)


EXT_MATERIAL = {".pdf", ".docx", ".pptx", ".txt", ".md", ".fotos"}
EXT_FOTO = {".jpg", ".jpeg", ".png", ".webp"}
EXT_VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
EXT_AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
VOZES_KOKORO = [
    {"id": "pf_dora", "nome": "Dora", "descricao": "feminina"},
    {"id": "pm_alex", "nome": "Alex", "descricao": "masculina"},
    {"id": "pm_santa", "nome": "Santa", "descricao": "masculina, grave"},
]


# ----------------------------------------------------------------------------- preferências
class Opcoes(BaseModel):
    modelo: Optional[str] = None
    estilo: Optional[str] = None
    modo: Optional[str] = None          # serie | unico
    episodios: Optional[Any] = None     # "auto" ou número
    voz: Optional[str] = None
    velocidade: Optional[float] = None
    musica: Optional[bool] = None
    perfil: Optional[str] = None        # id do perfil de personalidade ("" = nenhum)
    instrucoes: Optional[str] = None    # pedidos livres para o roteiro
    voz_explicita: Optional[bool] = None  # True: esta voz vale mesmo se a personalidade tiver outra
    formato: Optional[str] = None       # narrador | dialogo
    voz_dialogo: Optional[str] = None   # no diálogo: a voz de quem pergunta
    quiz: Optional[bool] = None         # quiz no fim de cada vídeo
    idioma: Optional[str] = None        # idioma e sotaque dos vídeos (idiomas.py), ex.: pt-BR, en-US
    desempenho: Optional[str] = None    # leve | equilibrado | maximo (uso do PC enquanto gera)
    placa: Optional[str] = None         # auto | 12 | 8 | 6 (memória da placa de vídeo)
    idioma_ui: Optional[str] = None     # pt | en: idioma da interface (só muda a tela e os avisos)


MODELOS_ANTIGOS = {"qwen3:14b", "qwen3:8b"}


def ler_preferencias() -> dict:
    try:
        prefs = json.loads(PREFERENCIAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    # 1.0: o padrão virou o Gemma 4 12B. Quem só tinha o modelo antigo salvo por ter
    # sido o padrão passa para o novo uma vez; depois disso a escolha da tela vale.
    if not prefs.get("modelos_1_0"):
        prefs["modelos_1_0"] = True
        if prefs.get("modelo") in MODELOS_ANTIGOS:
            prefs.pop("modelo")
        try:
            PREFERENCIAS.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    return prefs


def salvar_preferencias(op: Opcoes) -> None:
    atual = ler_preferencias()
    if op.placa and op.placa != atual.get("placa", "auto") and op.modelo is None:
        atual.pop("modelo", None)  # trocou a placa: volta para o modelo padrão dela
    atual.update({k: v for k, v in op.model_dump().items() if v is not None and k != "voz_explicita"})
    PREFERENCIAS.write_text(json.dumps(atual, ensure_ascii=False, indent=2), encoding="utf-8")


def montar_config(op: Opcoes):
    """config.yaml + o que foi escolhido na tela."""
    extra: dict = {"roteiro": {}, "narracao": {}, "musica": {}}
    if op.modelo:
        extra["roteiro"]["modelo"] = op.modelo
    if op.estilo:
        extra["roteiro"]["estilo"] = op.estilo
    if op.modo in ("serie", "unico"):
        extra["roteiro"]["modo"] = op.modo
    if op.episodios not in (None, "", 0, "0"):
        extra["roteiro"]["episodios"] = op.episodios
    if op.voz:
        extra["narracao"]["voz"] = op.voz
        if op.voz_explicita:
            extra["narracao"]["_voz_explicita"] = True
    if op.velocidade:
        extra["narracao"]["velocidade"] = float(op.velocidade)
    if op.musica is not None:
        extra["musica"]["ativado"] = bool(op.musica)
    if op.perfil is not None:
        extra["roteiro"]["perfil"] = op.perfil
    if op.instrucoes is not None:
        extra["roteiro"]["instrucoes"] = op.instrucoes.strip()
    if op.formato in ("narrador", "dialogo"):
        extra["roteiro"]["formato"] = op.formato
    if op.voz_dialogo:
        extra["narracao"]["voz_dialogo"] = op.voz_dialogo
    if op.quiz is not None:
        extra["roteiro"]["quiz"] = bool(op.quiz)
    if op.idioma:
        from ..idiomas import codigo
        extra["idioma"] = codigo(op.idioma)
    if op.desempenho in ("leve", "equilibrado", "maximo"):
        extra["desempenho"] = {"modo": op.desempenho}
    if op.placa in ("auto", "24", "12", "8", "6", "3", "personalizado"):
        extra.setdefault("desempenho", {})["placa"] = op.placa
    return carregar(extra)


class FalaEditada(BaseModel):
    texto: str
    imagem: str = ""
    quem: str = ""                    # diálogo: "a" ou "b"


class RoteiroEditado(BaseModel):
    titulo: str
    falas: list[FalaEditada]
    quiz: Optional[dict] = None       # {"pergunta", "opcoes", "correta"}; None = mantém; {} = sem quiz


class Pedido(BaseModel):
    projeto: str
    opcoes: Opcoes = Opcoes()
    so_roteiro: bool = False
    refazer: str = ""                 # "", tudo, roteiro, narracao, video, falas
    episodios: Optional[list[int]] = None
    falas: Optional[list[int]] = None  # refazer="falas": quais falas (0, 1, ...) do único episódio pedido
    fila: bool = False                # se já tiver um trabalho rodando, entra na fila em vez de dar erro


class Abrir(BaseModel):
    projeto: Optional[str] = None
    arquivo: Optional[str] = None
    recurso: Optional[str] = None  # gameplay | musica | imagens: abre essa pasta de recursos/


class Amostra(BaseModel):
    voz: str
    velocidade: float = 1.15
    emocao: Optional[str] = None
    texto: Optional[str] = None


# ----------------------------------------------------------------------------- trabalho em segundo plano
class Cancelado(Exception):
    pass


ETAPAS = [
    ("ler", "Ler o material"),
    ("resumir", "Resumir em tópicos"),
    ("planejar", "Planejar a série"),
    ("roteiros", "Escrever roteiros"),
    ("narrar", "Narrar"),
    ("legendas", "Sincronizar legendas"),
    ("montar", "Montar vídeos"),
]


class PipelineDaTela(Pipeline):
    """O mesmo Pipeline da linha de comando, só que avisando a tela do que está fazendo."""

    def __init__(self, trabalho: "Trabalho", *a, **kw):
        super().__init__(*a, **kw)
        self.trabalho = trabalho

    def log(self, msg: str) -> None:
        super().log(msg)
        self.trabalho.registrar(msg)

    def roteiros(self):
        self.trabalho.etapa("ler")
        return super().roteiros()

    def narrar(self, roteiros):
        self.trabalho.etapa("narrar")
        return super().narrar(roteiros)

    def legendar(self, roteiros, duracoes):
        self.trabalho.etapa("legendas")
        return super().legendar(roteiros, duracoes)

    def renderizar(self, roteiros, duracoes):
        self.trabalho.etapa("montar")
        return super().renderizar(roteiros, duracoes)


class Trabalho:
    """Um trabalho por vez na placa de vídeo. O que chega enquanto um roda entra na fila e começa
    sozinho quando o anterior termina (com erro ou não). Quem terminou vai para o histórico."""

    def __init__(self) -> None:
        self.trava = threading.Lock()
        self.thread: threading.Thread | None = None
        self.cancelar = False
        self.n = 0
        self.fila: list[dict] = []        # {"id", "projeto", "tipo", "alvo"}
        self.historico: list[dict] = []   # os últimos que terminaram, do mais novo ao mais velho
        self.ao_terminar = None           # chamado (fora da trava) com a entrada do histórico
        # Retomar depois de fechar no meio: o pedido do trabalho atual e os da fila ficam num arquivo.
        # Se o DoomResume fechar sem terminar, na próxima abertura eles aparecem como "interrompidos".
        self.arquivo: Path | None = None
        self.pedido: dict | None = None
        self.interrompidos: list[dict] = []
        self.pausada = False              # fila pausada: o atual termina e o próximo espera
        self._zerar("", "")

    def pausar(self, pausada: bool) -> None:
        with self.trava:
            self.pausada = pausada
            if not pausada and not self.ocupado() and self.fila:
                proximo = self.fila.pop(0)
                self._comecar(proximo["projeto"], proximo["tipo"], proximo["alvo"], proximo["id"], proximo.get("pedido"))

    def carregar_interrompidos(self, arquivo: Path) -> None:
        self.arquivo = arquivo
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
        except (OSError, ValueError):
            dados = {}
        itens = list(dados.get("interrompidos") or [])
        if dados.get("atual"):
            itens.append({**dados["atual"], "comecou": True})
        itens += [f for f in dados.get("fila") or []]
        self.interrompidos = [i for i in itens if isinstance(i, dict) and i.get("rota")]
        self._salvar()

    def _salvar(self) -> None:
        if self.arquivo is None:
            return
        dados = {"interrompidos": self.interrompidos,
                 "atual": self.pedido if self.estado == "rodando" else None,
                 "fila": [f["pedido"] for f in self.fila if f.get("pedido")]}
        try:
            if not any(dados.values()):
                self.arquivo.unlink(missing_ok=True)
                return
            tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
            tmp.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.arquivo)
        except OSError:  # nunca derruba um trabalho por causa disso
            pass

    def _zerar(self, projeto: str, tipo: str) -> None:
        self.id = self.n  # cada trabalho tem um número: a tela percebe quando um da fila emenda no outro
        self.projeto, self.tipo = projeto, tipo
        self.estado = "parado"  # parado | rodando | pronto | erro | cancelado
        self.etapa_atual = ""
        self.feitas: list[str] = []
        self.detalhe = ""
        self.linhas: list[dict] = []
        self.erro = ""
        self.inicio = time.time()
        self.fim = 0.0

    # chamados de dentro da thread do pipeline
    def etapa(self, chave: str) -> None:
        ordem = [e[0] for e in ETAPAS]
        if self.etapa_atual and self.etapa_atual != chave and self.etapa_atual not in self.feitas:
            self.feitas.append(self.etapa_atual)
        for anterior in ordem[: ordem.index(chave)]:
            if anterior not in self.feitas:
                self.feitas.append(anterior)
        self.etapa_atual = chave

    def registrar(self, msg: str) -> None:
        if self.cancelar:
            raise Cancelado()
        texto = msg.strip()
        self.linhas.append({"t": time.strftime("%H:%M:%S"), "msg": texto})
        del self.linhas[:-400]
        if texto.startswith("Resumindo"):
            self.etapa("resumir")
        elif texto.startswith("Planejando"):
            self.etapa("planejar")
        elif texto.startswith("Escrevendo roteiro") or texto.startswith("Usando"):
            self.etapa("roteiros")
        m = re.match(r"(Escrevendo roteiro|Narrando vídeo|Sincronizando legendas do vídeo|Montando vídeo) (\S+)", texto)
        if m:
            self.detalhe = f"{m.group(1).split()[0].lower()} {m.group(2).rstrip('.:')}"

    def ocupado(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def iniciar(self, projeto: str, tipo: str, alvo, fila: bool = False, chave: str = "",
                pedido: dict | None = None) -> int | None:
        """Começa agora. Se já tem um rodando: com fila=True entra na fila e devolve a posição
        (1 = o próximo); sem fila, erro 409."""
        with self.trava:
            if self.ocupado() or (fila and self.pausada and self.fila):
                if not fila:
                    raise HTTPException(409, "Já tem um trabalho rodando. Espere terminar ou pare ele.")
                chave = chave or f"{projeto}|{tipo}"
                if any(f["chave"] == chave for f in self.fila):
                    raise HTTPException(409, "Esse pedido já está na fila.")
                self.n += 1
                self.fila.append({"id": self.n, "projeto": projeto, "tipo": tipo, "alvo": alvo, "chave": chave,
                                  "pedido": pedido})
                self._salvar()
                return len(self.fila)
            self._comecar(projeto, tipo, alvo, pedido=pedido)
            return None

    def _comecar(self, projeto: str, tipo: str, alvo, id_: int | None = None,
                 pedido: dict | None = None) -> None:  # com a trava na mão
        if id_ is None:
            self.n += 1
        self._zerar(projeto, tipo)
        if id_ is not None:
            self.id = id_
            self.linhas.append({"t": time.strftime("%H:%M:%S"), "msg": "Próximo da fila começou."})
        self.cancelar = False
        self.estado = "rodando"
        self.pedido = pedido
        self._salvar()
        self.thread = threading.Thread(target=self._rodar, args=(alvo,), daemon=True)
        self.thread.start()

    def tirar_da_fila(self, id_: int | None = None, projeto: str | None = None) -> int:
        """Tira um item (pelo id), os de um projeto, ou tudo (sem argumentos). Devolve quantos saíram."""
        with self.trava:
            antes = len(self.fila)
            self.fila = [f for f in self.fila if not (
                (id_ is None and projeto is None) or f["id"] == id_ or (projeto is not None and f["projeto"] == projeto))]
            self._salvar()
            return antes - len(self.fila)

    def _rodar(self, alvo) -> None:
        try:
            alvo()
            if self.etapa_atual and self.etapa_atual not in self.feitas:
                self.feitas.append(self.etapa_atual)
            self.estado = "pronto"
        except Cancelado:
            self.estado = "cancelado"
            self.linhas.append({"t": time.strftime("%H:%M:%S"), "msg": "Parado. O que já ficou pronto foi salvo."})
        except Exception as e:  # noqa: BLE001 - qualquer erro vai para a tela
            import traceback

            from ..erros import explicar
            traceback.print_exc()  # o técnico vai para recursos/interface.log; na tela, a explicação
            self.estado = "erro"
            self.erro = explicar(e)
            self.linhas.append({"t": time.strftime("%H:%M:%S"), "msg": f"ERRO: {self.erro}"})
        finally:
            self.fim = time.time()
            feito = {"id": self.id, "projeto": self.projeto, "tipo": self.tipo, "estado": self.estado,
                     "erro": self.erro, "segundos": round(self.fim - self.inicio), "hora": time.strftime("%H:%M")}
            with self.trava:
                self.historico = [feito, *self.historico][:15]
                self.pedido = None
                proximo = self.fila.pop(0) if self.fila and not self.pausada else None
                if proximo:
                    self._comecar(proximo["projeto"], proximo["tipo"], proximo["alvo"], proximo["id"], proximo.get("pedido"))
                else:
                    self._salvar()
            if self.ao_terminar:
                try:
                    self.ao_terminar(feito, restam=len(self.fila) + (1 if proximo else 0))
                except Exception:  # noqa: BLE001 - o aviso nunca derruba a fila
                    pass

    def resumo(self) -> dict:
        return {
            "projeto": self.projeto, "tipo": self.tipo, "estado": self.estado,
            "etapa": self.etapa_atual, "feitas": self.feitas, "detalhe": self.detalhe,
            "etapas": [{"id": k, "nome": n} for k, n in ETAPAS],
            "linhas": self.linhas[-200:], "erro": self.erro,
            "segundos": round((self.fim or time.time()) - self.inicio),
            "id": self.id, "fila": [{k: f[k] for k in ("id", "projeto", "tipo")} for f in self.fila],
            "historico": self.historico, "pausada": self.pausada,
            "interrompidos": [{"projeto": i.get("projeto", ""), "tipo": i.get("tipo", ""), "comecou": bool(i.get("comecou"))}
                              for i in self.interrompidos],
        }


# ----------------------------------------------------------------------------- projetos em disco
def pasta_saida() -> Path:
    return caminho(carregar().saida)


def pasta_projeto(nome: str) -> Path:
    p = (pasta_saida() / nome).resolve()
    if p.parent != pasta_saida().resolve() or not p.is_dir():
        raise HTTPException(404, "Projeto não encontrado")
    return p


def material_do_projeto(p: Path) -> Path | None:
    for arq in sorted(p.iterdir()):
        if arq.is_file() and arq.suffix.lower() in EXT_MATERIAL:
            return arq
    return None


def ler(p: Path, padrao=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def info_projeto(p: Path) -> dict:
    plano = ler(p / "plano.json", {}) or {}
    roteiros = sorted((p / "roteiros").glob("ep*.json"))
    videos = sorted(v for v in (p / "videos").glob("*.mp4")) if (p / "videos").is_dir() else []
    mat = material_do_projeto(p)
    texto = p / "texto.txt"
    return {
        "nome": p.name,
        "titulo": plano.get("titulo_serie") or p.name,
        "material": mat.name if mat else "",
        "oculto": (p / ".oculto").exists(),  # tirado da lista Recentes (os arquivos continuam)
        "caracteres": len(texto.read_text(encoding="utf-8")) if texto.exists() else None,
        "episodios": len(plano.get("episodios", [])) or len(roteiros),
        "roteiros": len(roteiros),
        "videos": len(videos),
        "fotos": len(mat.read_text(encoding="utf-8").split()) if mat and mat.suffix == ".fotos" else 0,
        "alterado": max((f.stat().st_mtime for f in p.rglob("*") if f.is_file()), default=p.stat().st_mtime),
    }


def abrir_no_explorer(alvo: Path) -> None:
    alvo.mkdir(parents=True, exist_ok=True)
    try:
        if sys.platform == "win32":
            os.startfile(str(alvo))  # noqa: S606 - abre o Explorer
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(alvo)])
        else:
            subprocess.Popen(["xdg-open", str(alvo)])
    except OSError:
        pass  # sem gerenciador de arquivos: a pasta foi criada do mesmo jeito


def ep_da_pasta(p: Path, n: int) -> Path:
    return p / f"ep{n:02d}"


def apagar_videos(p: Path, so: set[int] | None) -> None:
    for v in (p / "videos").glob("*.mp4"):
        try:
            n = int(v.name[:2])
        except ValueError:
            continue
        if so is None or n in so:
            v.unlink(missing_ok=True)


def apagar_narracoes(p: Path, so: set[int] | None) -> None:
    for ep in p.glob("ep[0-9][0-9]"):
        n = int(ep.name[2:])
        if so is None or n in so:
            invalidar_episodio(p, n)


# ----------------------------------------------------------------------------- sistema
def info_gpu() -> dict | None:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        nome, usado, total = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return {"nome": nome.replace("NVIDIA GeForce ", ""), "usado_mb": int(usado), "total_mb": int(total)}
    except Exception:  # noqa: BLE001 - sem placa NVIDIA, sem nvidia-smi etc.
        return None


def modelos_ollama(url: str) -> tuple[bool, list[str]]:
    try:
        r = requests.get(f"{url.rstrip('/')}/api/tags", timeout=3)
        r.raise_for_status()
        return True, sorted(m["name"] for m in r.json().get("models", []))
    except (requests.RequestException, ValueError):
        return False, []


def contar(pasta: Path, extensoes: set[str]) -> int:
    return sum(1 for p in pasta.glob("*") if p.suffix.lower() in extensoes) if pasta.is_dir() else 0


# ----------------------------------------------------------------------------- vozes e personalidades
# Vêm de doomresume/vozes.py e doomresume/personalidades.py. Enquanto eles não existirem
# (versão antiga), a tela mostra só as vozes do Kokoro e esconde as personalidades.
def _modulo(nome: str):
    try:
        return importlib.import_module(f"doomresume.{nome}")
    except ImportError:
        return None


def para_dict(obj) -> dict:
    if obj is None:
        return {}
    if hasattr(obj, "para_dict"):
        d = obj.para_dict()
    elif dataclasses.is_dataclass(obj):
        d = dataclasses.asdict(obj)
    elif isinstance(obj, dict):
        d = dict(obj)
    else:
        d = {k: v for k, v in vars(obj).items() if not k.startswith("_")}
    for k, v in list(d.items()):
        if isinstance(v, Path):
            d[k] = str(v)
    return d


def cfg_com_idioma():
    """O config com o idioma escolhido na tela (fica nas preferências)."""
    idioma = ler_preferencias().get("idioma")
    return carregar({"idioma": idioma}) if idioma else carregar()


def lista_vozes_curta(cfg) -> list[dict]:
    """Vozes que dá para escolher agora: as do banco (motor qwen) ou as fixas do Kokoro."""
    V = _modulo("vozes")
    if cfg.narracao.motor == "kokoro" or V is None:
        return VOZES_KOKORO
    if cfg.narracao.motor != "qwen":
        return [{"id": cfg.narracao.voz, "nome": str(cfg.narracao.voz), "descricao": cfg.narracao.motor}]
    try:
        vozes = [para_dict(v) for v in V.listar()]
    except Exception:  # noqa: BLE001 - banco de vozes com problema: cai no Kokoro
        return VOZES_KOKORO
    from ..idiomas import voz_no_idioma
    return [{"id": v.get("nome"), "nome": v.get("rotulo") or voz_no_idioma(str(v.get("nome", "")), "pt-BR").replace("_", " ").capitalize(),
             "descricao": v.get("descricao", ""), "idioma": v.get("idioma") or "pt-BR"} for v in vozes]


def info_voz(v) -> dict:
    d = para_dict(v)
    arq = getattr(v, "arquivo", None) or d.get("arquivo")
    pronta = getattr(v, "pronta", None)
    if pronta is None:
        pronta = d.get("pronta", bool(arq and Path(arq).exists()))
    return {
        "nome": d.get("nome", ""), "descricao": d.get("descricao", ""), "genero": d.get("genero", ""),
        "tags": list(d.get("tags", []) or []), "origem": d.get("origem", ""), "pronta": bool(pronta),
        "atualizar": bool(getattr(v, "desatualizada", False)),  # criada com o sotaque antigo
        "audio": f"/api/vozes/{d.get('nome', '')}/referencia" if pronta else None,
        "idioma": d.get("idioma") or "pt-BR",
    }


def normalizar_grupos(cat) -> list[dict]:
    if isinstance(cat, dict):
        cat = [{"nome": k, "tracos": v} for k, v in cat.items()]
    grupos = []
    for g in cat:
        g = para_dict(g)
        tracos = []
        for tr in g.get("tracos") or g.get("itens") or []:
            tr = para_dict(tr)
            tracos.append({"id": tr.get("id"), "rotulo": tr.get("rotulo") or tr.get("nome") or tr.get("id"),
                           "emoji": tr.get("emoji", ""), "descricao": tr.get("descricao", "")})
        grupos.append({"id": g.get("id", ""), "nome": g.get("rotulo") or g.get("nome") or g.get("grupo") or "",
                       "tracos": tracos})
    return grupos


def para_perfil(P, d: dict):
    d = {k: v for k, v in d.items() if not k.startswith("_")}
    Perfil = getattr(P, "Perfil", None)
    return Perfil.de_dict(d) if Perfil is not None and hasattr(Perfil, "de_dict") else d


def compilado(P, d: dict) -> dict:
    r = P.compilar(para_perfil(P, d))
    if isinstance(r, tuple):
        r = dict(zip(("personalidade", "emocao", "velocidade"), r))
    return para_dict(r)


# ----------------------------------------------------------------------------- app
def criar_app() -> FastAPI:
    app = FastAPI(title="DoomResume", docs_url=None, redoc_url=None)
    trabalho = Trabalho()

    def avisar_fim(feito: dict, restam: int = 0) -> None:
        """Aviso do Windows quando um roteiro ou vídeo fica pronto (ou dá erro), para quem deixou
        rodando e foi fazer outra coisa. Trabalhos de poucos segundos não avisam."""
        if feito["tipo"] not in ("roteiro", "videos") or feito["estado"] not in ("pronto", "erro"):
            return
        if not (carregar().get("avisos") or {}).get("notificacao", True):
            return
        if feito["segundos"] < 30 and not restam:
            return
        from .. import avisos
        try:
            titulo_proj = info_projeto(pasta_projeto(feito["projeto"]))["titulo"]
        except HTTPException:
            titulo_proj = feito["projeto"]
        en = ler_preferencias().get("idioma_ui") == "en"
        if feito["estado"] == "erro":
            titulo = "Something went wrong in DoomResume" if en else "Deu erro no DoomResume"
        elif feito["tipo"] == "roteiro":
            titulo = "Scripts ready to review" if en else "Roteiros prontos para revisar"
        else:
            titulo = "Videos ready!" if en else "Vídeos prontos!"
        fila = (f" · {restam} more in the queue" if en else f" · ainda {restam} na fila") if restam else ""
        texto = titulo_proj + fila
        avisos.notificar(titulo, texto)

    trabalho.ao_terminar = avisar_fim
    try:
        trabalho.carregar_interrompidos(pasta_saida() / ".trabalhos.json")
    except OSError:
        pass
    trava_amostra = threading.Lock()

    @app.exception_handler(Exception)
    async def erro_inesperado(request: Request, exc: Exception):
        """Qualquer erro não tratado vira uma mensagem clara na tela (e o técnico vai para o log)."""
        import traceback

        from fastapi.responses import JSONResponse

        from ..erros import explicar
        traceback.print_exception(exc)
        return JSONResponse({"detail": explicar(exc)}, status_code=500)

    @app.get("/")
    def raiz():
        return RedirectResponse("/index.html")

    @app.get("/fonte-legenda.ttf")
    def fonte_legenda():
        return FileResponse(APP / "fontes" / "Anton-Regular.ttf", media_type="font/ttf")

    @app.get("/api/sistema")
    def sistema():
        cfg = carregar()
        ok, modelos = modelos_ollama(cfg.roteiro.url)
        from .. import favoritos as F
        estilos = [e["id"] for e in F.estilos()]
        pref = ler_preferencias()
        r = cfg.roteiro
        from ..idiomas import codigo
        from ..idiomas import lista as lista_idiomas
        padrao = {
            "perfil": r.get("perfil", "") or "", "instrucoes": r.get("instrucoes", "") or "",
            "modelo": cfg.roteiro.modelo, "estilo": cfg.roteiro.estilo, "modo": cfg.roteiro.modo,
            "episodios": cfg.roteiro.episodios, "voz": cfg.narracao.voz,
            "velocidade": float(cfg.narracao.velocidade), "musica": bool(cfg.musica.ativado),
            "formato": r.get("formato") or "narrador", "voz_dialogo": cfg.narracao.get("voz_dialogo") or "",
            "quiz": bool(r.get("quiz", True)), "idioma": codigo(cfg),
            "desempenho": (cfg.get("desempenho") or {}).get("modo") or "equilibrado",
            "placa": str((cfg.get("desempenho") or {}).get("placa") or "auto"),
        }
        padrao.update({k: v for k, v in pref.items() if k in padrao})
        return {
            "ollama": ok, "modelos": modelos, "estilos": estilos, "vozes": lista_vozes_curta(cfg),
            "motor_voz": cfg.narracao.motor, "gpu": info_gpu(),
            "gameplay": contar(caminho(cfg.fundo.pasta), EXT_VIDEO),
            "musicas": contar(caminho(cfg.musica.pasta), EXT_AUDIO),
            "imagens": contar(caminho(cfg.imagens.pasta), {".png", ".jpg", ".jpeg", ".webp"}),
            "padrao": padrao, "pasta_saida": str(pasta_saida()), "idiomas": lista_idiomas(),
            "placa_aplicada": cfg.desempenho.get("placa_aplicada", 12),
        }

    @app.get("/api/verificacao")
    def verificacao():
        """Assistente da primeira vez: o que falta no PC para gerar vídeos, com o que fazer em cada caso."""
        cfg = carregar()
        itens = []

        def item(id_, nome, estado, texto, acao=None):
            itens.append({"id": id_, "nome": nome, "estado": estado, "texto": texto, "acao": acao})

        ok, modelos = modelos_ollama(cfg.roteiro.url)
        if not ok:
            item("ollama", "Ollama (a IA que escreve os roteiros)", "erro",
                 "Não respondeu. Abra o Ollama (ícone da lhama perto do relógio) e clique em Verificar de novo. "
                 "Se ele não está instalado, clique em Instalar o que falta.", "instalador")
        else:
            item("ollama", "Ollama (a IA que escreve os roteiros)", "ok", "Aberto e respondendo.")
            m = cfg.roteiro.modelo
            if m in modelos or f"{m}:latest" in modelos:
                item("modelo", f"Modelo de texto {m}", "ok", "Baixado.")
            else:
                item("modelo", f"Modelo de texto {m}", "erro",
                     f"Não está baixado. Clique em Instalar o que falta (ou rode no Prompt de Comando: ollama pull {m})"
                     + (f". Ou escolha um que você já tem: {', '.join(modelos[:4])}" if modelos else ""), "instalador")
            mv = cfg.roteiro.get("modelo_visao") or m
            if mv == m and (m in modelos or f"{m}:latest" in modelos):
                item("visao", "Leitura de fotos do caderno", "ok", f"Feita pelo mesmo modelo ({m}).")
            elif mv in modelos or f"{mv}:latest" in modelos:
                item("visao", "Leitura de fotos do caderno (opcional)", "ok", f"{mv} baixado.")
            else:
                item("visao", "Leitura de fotos do caderno (opcional)", "aviso",
                     f"Para mandar fotos como material, rode no Prompt de Comando: ollama pull {mv}")
        gpu = info_gpu()
        I = _modulo("instalacao")
        torch_v = I.versao_torch() if I else None
        if gpu and (not torch_v or I.torch_usa_gpu(torch_v)):
            from ..desempenho import PLACAS
            pa = cfg.desempenho.get("placa_aplicada", 12)
            extra_txt = f" Modo {PLACAS[pa]['nome'] if pa in PLACAS else 'personalizado'}: {cfg.roteiro.modelo}."
            item("gpu", "Placa de vídeo", "ok", f"{gpu['nome']} com {round(gpu['total_mb'] / 1024)} GB.{extra_txt}")
        elif gpu:
            item("gpu", "Placa de vídeo", "aviso",
                 f"{gpu['nome']} encontrada, mas o torch instalado ({torch_v}) só usa o processador: a voz vai ficar bem lenta.")
        else:
            item("gpu", "Placa de vídeo", "aviso", "Nenhuma placa NVIDIA encontrada: tudo funciona, mas bem mais devagar.")
        if shutil.which("ffmpeg"):
            item("ffmpeg", "FFmpeg (monta os vídeos)", "ok", "Encontrado.")
        else:
            item("ffmpeg", "FFmpeg (monta os vídeos)", "erro",
                 "Não encontrado. Clique em Instalar o que falta (o DoomResume fecha, instala e abre de novo).",
                 "instalador")
        if cfg.narracao.motor == "qwen" and I is not None:
            V = _modulo("vozes")
            prontas = len(V.listar()) if V else 0
            if not I.motor_instalado():
                item("vozes", "Vozes naturais (Qwen3-TTS)", "aviso",
                     "Ainda não instaladas: os vídeos saem com a voz reserva, mais robótica.", "vozes")
            elif not prontas:
                item("vozes", "Vozes naturais (Qwen3-TTS)", "aviso",
                     "Motor instalado, mas nenhuma voz criada ainda.", "vozes")
            else:
                item("vozes", "Vozes naturais (Qwen3-TTS)", "ok", f"{prontas} voz{'es' if prontas > 1 else ''} pronta{'s' if prontas > 1 else ''}.")
        n = contar(caminho(cfg.fundo.pasta), EXT_VIDEO)
        item("gameplay", "Vídeos de gameplay", "ok" if n else "erro",
             f"{n} vídeo{'s' if n > 1 else ''} para sortear." if n else
             "Nenhum ainda. Coloque pelo menos um vídeo (Minecraft parkour, Subway Surfers...) na pasta.", "gameplay")
        n = contar(caminho(cfg.musica.pasta), EXT_AUDIO)
        item("musica", "Músicas de fundo (opcional)", "ok" if n else "aviso",
             f"{n} música{'s' if n > 1 else ''}." if n else "Nenhuma: os vídeos saem sem música de fundo.", "musica")
        n = contar(caminho(cfg.imagens.pasta), {".png", ".jpg", ".jpeg", ".webp"})
        item("imagens", "Imagens e memes (opcional)", "ok" if n else "aviso",
             f"{n} {'imagens' if n > 1 else 'imagem'}." if n else "Nenhuma: os vídeos saem sem as imagens que pipocam.", "imagens")
        from ..config import RECURSOS
        from ..erros import pastas_sem_permissao
        ruins = pastas_sem_permissao([RECURSOS, pasta_saida()])
        if ruins:
            item("permissoes", "Permissão para gravar nas pastas", "erro",
                 f"O Windows não deixa gravar em {len(ruins)} pasta{'s' if len(ruins) > 1 else ''} (ex.: {ruins[0]}). "
                 "Por isso só funcionava como Administrador. Clique em Consertar: o Windows pede confirmação uma vez.",
                 "permissoes")
        return {"itens": itens, "pronto": not any(i["estado"] == "erro" for i in itens)}

    @app.post("/api/instalador/abrir")
    def abrir_instalador():
        """Fecha o DoomResume e roda o instalador (instala o que falta e abre o programa de novo)."""
        if trabalho.estado == "rodando":
            raise HTTPException(409, "Espere o trabalho atual terminar antes de instalar.")
        ps1 = APP / "instalador" / "instalar.ps1"
        if sys.platform != "win32" or not ps1.exists():
            raise HTTPException(400, "O instalador só roda no Windows.")
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), cwd=str(APP.parent.parent))
        threading.Timer(1.5, lambda: os._exit(0)).start()
        return {"ok": True}

    @app.post("/api/permissoes/consertar")
    def consertar_permissoes():
        from ..config import RAIZ
        from ..erros import consertar_permissoes as consertar
        from ..erros import pastas_sem_permissao
        try:
            consertar(RAIZ)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, f"Não deu para consertar: {e}. Se você recusou o pedido do Windows, tente de novo.") from e
        saida = pasta_saida()
        if saida.resolve().is_relative_to(RAIZ.resolve()) is False:
            try:
                consertar(saida)
            except Exception:  # noqa: BLE001
                pass
        from ..config import RECURSOS
        ruins = pastas_sem_permissao([RECURSOS, saida])
        if ruins:
            raise HTTPException(400, f"Ainda não dá para gravar em {ruins[0]}. Feche o DoomResume, clique com o botão "
                                     "direito na pasta > Propriedades > Segurança e dê Controle total ao seu usuário.")
        return {"ok": True}

    @app.get("/api/projetos")
    def projetos():
        base = pasta_saida()
        if not base.is_dir():
            return []
        lista = [info_projeto(p) for p in base.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))]
        return sorted(lista, key=lambda x: x["alterado"], reverse=True)

    def _gravar_material(pasta: Path, nome: str, dados: bytes) -> None:
        if trabalho.ocupado() and trabalho.projeto == pasta.name:
            raise HTTPException(409, "Esse material está gerando agora. Espere terminar para mandar outra versão dele.")
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / ".oculto").unlink(missing_ok=True)  # mandou de novo: volta para os Recentes
        antigo = material_do_projeto(pasta)
        if antigo and (antigo.name != nome or antigo.read_bytes() != dados):
            # Material novo ou atualizado: o texto extraído e os tópicos do antigo não valem mais
            # (os roteiros ficam, para você decidir se reescreve).
            for velho in ("texto.txt", "topicos.json"):
                (pasta / velho).unlink(missing_ok=True)
            antigo.unlink()
            if antigo.suffix == ".fotos" and nome != antigo.name:
                shutil.rmtree(pasta / "fotos", ignore_errors=True)
        (pasta / nome).write_bytes(dados)

    @app.post("/api/material/link")
    def material_link(dados: dict):
        """Uma página da web vira material: o texto dela é salvo como .md no projeto."""
        from ..leitura import pagina_web
        url = str(dados.get("url") or "").strip()
        if not url or " " in url:
            raise HTTPException(400, "Cole o endereço da página (ex.: https://pt.wikipedia.org/wiki/Fotossíntese).")
        try:
            titulo, texto = pagina_web(url)
        except Exception as e:  # noqa: BLE001 - a mensagem vai para a tela
            raise HTTPException(400, f"Não consegui abrir esse link: {e}") from e
        if len(texto) < 200:
            raise HTTPException(400, "Quase nenhum texto nessa página (ela pode precisar de login ou ser só vídeo).")
        titulo = re.split(r"\s[|–—-]\s", titulo)[0].strip() or "pagina"
        pasta = pasta_saida() / slug(titulo)
        _gravar_material(pasta, f"{slug(titulo)}.md", f"# {titulo}\n\nFonte: {url}\n\n{texto}\n".encode("utf-8"))
        info = info_projeto(pasta)
        info.update(paginas=None, caracteres=len(texto))
        return info

    @app.post("/api/material")
    async def enviar_material(request: Request):
        nome = Path(unquote(request.headers.get("x-nome", ""))).name
        ext = Path(nome).suffix.lower()
        if ext not in EXT_MATERIAL - {".fotos"} and ext not in EXT_FOTO:
            raise HTTPException(400, "Use PDF, DOCX, PPTX, TXT, MD ou fotos (JPG, PNG).")
        dados = await request.body()
        if not dados:
            raise HTTPException(400, "Arquivo vazio.")
        if ext in EXT_FOTO:
            # Fotos de caderno: ficam em fotos/ e o material é a lista delas (<projeto>.fotos).
            # X-Juntar: <projeto> põe esta foto no mesmo material das anteriores.
            juntar = unquote(request.headers.get("x-juntar", ""))
            pasta = pasta_projeto(juntar) if juntar else pasta_saida() / slug(Path(nome).stem)
            manifesto = pasta / f"{pasta.name}.fotos"
            lista = manifesto.read_text(encoding="utf-8").split() if juntar and manifesto.exists() else []
            destino = pasta / "fotos" / f"{len(lista) + 1:03d}{ext}"
            novo = "\n".join(lista + [destino.name]) + "\n"
            if not juntar:
                _gravar_material(pasta, manifesto.name, novo.encode("utf-8"))
            else:
                if trabalho.ocupado() and trabalho.projeto == pasta.name:
                    raise HTTPException(409, "Esse material está gerando agora.")
                manifesto.write_text(novo, encoding="utf-8")
                for velho in ("texto.txt", "topicos.json"):
                    (pasta / velho).unlink(missing_ok=True)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(dados)
            destino.with_suffix(destino.suffix + ".txt").unlink(missing_ok=True)
            info = info_projeto(pasta)
            info.update(paginas=len(lista) + 1, fotos=len(lista) + 1)
            return info
        pasta = pasta_saida() / slug(Path(nome).stem)
        _gravar_material(pasta, nome, dados)
        info = info_projeto(pasta)
        info["paginas"] = None
        if ext == ".pdf":
            try:
                import pymupdf
                with pymupdf.open(pasta / nome) as doc:
                    info["paginas"] = doc.page_count
                    if info["caracteres"] is None:
                        info["caracteres"] = sum(len(pg.get_text()) for pg in doc)
            except Exception:  # noqa: BLE001 - só informativo
                pass
        elif info["caracteres"] is None and ext in (".txt", ".md"):
            info["caracteres"] = len(dados.decode("utf-8", "ignore"))
        return info

    @app.get("/api/projetos/{nome}")
    def projeto(nome: str):
        p = pasta_projeto(nome)
        info = info_projeto(p)
        plano = ler(p / "plano.json", {}) or {}
        eps = []
        for i, ep in enumerate(plano.get("episodios", []), 1):
            rot = ler(p / "roteiros" / f"ep{i:02d}.json")
            tempos = ler(ep_da_pasta(p, i) / "roteiro_tempos.json")
            videos = list((p / "videos").glob(f"{i:02d} - *.mp4")) if (p / "videos").is_dir() else []
            eps.append({
                "numero": i, "titulo": (rot or ep).get("titulo", ep.get("titulo", "")),
                "roteiro": rot, "duracao": tempos.get("duracao") if tempos else None,
                # o que foi narrado, com o tempo de cada fala no vídeo (para refazer só uma fala)
                "narradas": [{"texto": f.get("texto", ""), "inicio": f.get("inicio", 0), "fim": f.get("fim", 0)}
                             for f in ((tempos or {}).get("roteiro") or {}).get("falas", [])],
                "video": f"/arquivos/{nome}/videos/{videos[0].name}" if videos else None,
                "capa": f"/api/projetos/{nome}/capa/{i}" if videos else None,
            })
        info["lista"] = eps
        return info

    @app.put("/api/projetos/{nome}/roteiros/{n}")
    def salvar_roteiro(nome: str, n: int, dados: RoteiroEditado):
        p = pasta_projeto(nome)
        if trabalho.ocupado() and trabalho.projeto == nome:
            raise HTTPException(409, "Esse material está gerando agora. Sua edição fica guardada aqui e é salva quando terminar.")
        arq = p / "roteiros" / f"ep{n:02d}.json"
        atual = ler(arq)
        if not atual:
            raise HTTPException(404, "Roteiro não encontrado")
        dialogo = (atual.get("formato") == "dialogo")
        falas = [{"texto": f.texto.strip(), "imagem": f.imagem.strip().lower(),
                  "quem": (("b" if f.quem == "b" else "a") if dialogo else "")}
                 for f in dados.falas if f.texto.strip()]
        if not falas:
            raise HTTPException(400, "O roteiro precisa de pelo menos uma fala.")
        mudar = {"titulo": dados.titulo.strip() or atual["titulo"], "falas": falas}
        if dados.quiz is not None:
            from ..modelos import quiz_valido
            q = quiz_valido(dados.quiz)
            if dados.quiz and not q:
                raise HTTPException(400, "O quiz precisa de pergunta, 3 opções preenchidas e a certa marcada.")
            mudar["quiz"] = q
        novo = Roteiro.de_dict({**atual, **mudar}).para_dict()
        if novo != Roteiro.de_dict(atual).para_dict():  # roteiro de versão antiga não conta como mudança
            arq.write_text(json.dumps(novo, ensure_ascii=False, indent=2), encoding="utf-8")
            invalidar_episodio(p, n)
        return {"ok": True}

    @app.post("/api/gerar")
    def gerar(ped: Pedido):
        p = pasta_projeto(ped.projeto)
        mat = material_do_projeto(p)
        if mat is None:
            raise HTTPException(400, "Esse projeto não tem o arquivo do material.")
        if trava_amostra.locked() and not trabalho.ocupado():
            raise HTTPException(409, "Espere a amostra de voz terminar: a placa de vídeo está ocupada.")
        so = set(ped.episodios) if ped.episodios else None
        if not so:  # trocar a voz de um vídeo só não muda a voz padrão
            salvar_preferencias(ped.opcoes)
        cfg = montar_config(ped.opcoes)  # as opções valem como estavam na hora do pedido, mesmo na fila
        refazer = ped.refazer if ped.refazer in ("tudo", "roteiro", "narracao", "video", "falas") else ""
        if refazer == "falas" and (not so or len(so) != 1 or not ped.falas):
            raise HTTPException(400, "Para refazer falas, escolha um vídeo e pelo menos uma fala.")

        def alvo():
            nonlocal refazer
            # Refazer só alguns episódios: apaga o que precisa sair de novo (só quando for a vez
            # deste pedido) e deixa o pipeline refazer.
            if so and refazer == "narracao":
                apagar_narracoes(p, so)
                refazer = ""
            elif so and refazer == "video":
                apagar_videos(p, so)
                refazer = ""
            pipe = PipelineDaTela(trabalho, cfg, mat, "" if refazer == "falas" else refazer, so)
            pipe.pasta = p  # o projeto já existe com esse nome
            from ..desempenho import prioridade
            with prioridade(cfg):  # o PC continua respondendo enquanto gera
                if refazer == "falas":  # narra de novo só essas falas; o resto do pipeline refaz legendas e vídeo
                    pipe.refazer_falas(next(iter(so)), ped.falas)
                pipe.rodar(ped.so_roteiro)

        chave = json.dumps([ped.projeto, ped.so_roteiro, refazer, sorted(so or []), sorted(ped.falas or []),
                            ped.opcoes.model_dump() if hasattr(ped.opcoes, "model_dump") else ped.opcoes.dict()])
        tipo = "roteiro" if ped.so_roteiro else "videos"
        dados_ped = ped.model_dump() if hasattr(ped, "model_dump") else ped.dict()
        posicao = trabalho.iniciar(ped.projeto, tipo, alvo, fila=ped.fila, chave=chave,
                                   pedido={"rota": "gerar", "projeto": ped.projeto, "tipo": tipo, "dados": dados_ped})
        return {**trabalho.resumo(), "posicao_na_fila": posicao}

    @app.get("/api/trabalho")
    def ver_trabalho():
        return trabalho.resumo()

    @app.post("/api/interrompidos/continuar")
    def continuar_interrompidos():
        """O DoomResume fechou no meio de um trabalho: pede tudo de novo, na mesma ordem. Cada etapa já
        pronta (texto, roteiros, narrações, vídeos) fica salva em disco e é pulada: continua de onde parou."""
        itens, trabalho.interrompidos = trabalho.interrompidos, []
        trabalho._salvar()
        feitos, erros = 0, []
        for item in itens:
            dados = dict(item.get("dados") or {})
            try:
                if item.get("rota") == "gerar":
                    if item.get("comecou") and dados.get("refazer") in ("tudo", "roteiro"):
                        dados["refazer"] = ""  # o que era para refazer já foi apagado quando começou
                    dados["fila"] = True
                    gerar(Pedido(**dados))
                elif item.get("rota") == "vozes":
                    criar_catalogo({**dados, "fila": True})
                else:
                    continue
                feitos += 1
            except HTTPException as e:
                erros.append(f"{item.get('projeto') or 'vozes'}: {e.detail}")
            except Exception as e:  # noqa: BLE001 - pedido salvo por uma versão antiga, por exemplo
                erros.append(f"{item.get('projeto') or 'vozes'}: {e}")
        return {**trabalho.resumo(), "retomados": feitos, "erros": erros}

    @app.post("/api/interrompidos/descartar")
    def descartar_interrompidos():
        trabalho.interrompidos = []
        trabalho._salvar()
        return trabalho.resumo()

    @app.post("/api/trabalho/parar")
    def parar(dados: Optional[dict] = None):
        """Para o trabalho atual; o próximo da fila começa em seguida. Com {"tudo": true}, esvazia a fila antes."""
        if dados and dados.get("tudo"):
            trabalho.tirar_da_fila()
        if trabalho.estado == "rodando":
            trabalho.cancelar = True
        return {"ok": True}

    @app.post("/api/autoteste")
    def autoteste(dados: Optional[dict] = None):
        """Teste completo deste PC (Verificar o PC > Teste completo): cada peça de verdade, com um vídeo curto."""
        from .. import autoteste as A
        rapido = bool((dados or {}).get("rapido"))

        def alvo():
            trabalho.etapa_atual = "ler"
            A.Autoteste(carregar(), log=trabalho.registrar, rapido=rapido).rodar()

        trabalho.iniciar("Teste completo", "autoteste", alvo, fila=True, chave="autoteste")
        return trabalho.resumo()

    @app.post("/api/fila/pausar")
    def pausar_fila(dados: Optional[dict] = None):
        """Pausa a fila (o trabalho atual termina; os outros esperam) ou continua ({"pausada": false})."""
        trabalho.pausar(bool((dados or {}).get("pausada", True)))
        return trabalho.resumo()

    @app.delete("/api/fila/{id_}")
    def tirar_da_fila(id_: int):
        if not trabalho.tirar_da_fila(id_):
            raise HTTPException(404, "Esse item já saiu da fila.")
        return trabalho.resumo()

    @app.get("/api/projetos/{nome}/figuras")
    def listar_figuras(nome: str):
        """Imagens tiradas do material (PDF, PPTX, DOCX): chave fig1, fig2... para usar nas falas."""
        from ..figuras import carregar
        return [{"chave": f["chave"], "pagina": f.get("pagina", 0), "contexto": f.get("contexto", ""),
                 "url": f"/api/projetos/{quote(nome)}/figuras/{f['arquivo']}"} for f in carregar(pasta_projeto(nome))]

    @app.get("/api/projetos/{nome}/figuras/{arquivo}")
    def arquivo_figura(nome: str, arquivo: str):
        from ..figuras import pasta_figuras
        pasta = pasta_figuras(pasta_projeto(nome)).resolve()
        alvo = (pasta / arquivo).resolve()
        if alvo.parent != pasta or not alvo.is_file() or alvo.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise HTTPException(404)
        return FileResponse(alvo, headers={"Cache-Control": "no-cache"})

    @app.get("/api/projetos/{nome}/capa/{n}")
    def capa(nome: str, n: int):
        p = pasta_projeto(nome)
        videos = list((p / "videos").glob(f"{n:02d} - *.mp4"))
        if not videos:
            raise HTTPException(404)
        destino = p / "videos" / ".capas" / f"{n:02d}.jpg"
        if not destino.exists() or destino.stat().st_mtime < videos[0].stat().st_mtime:
            destino.parent.mkdir(exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3", "-i", str(videos[0]), "-frames:v", "1",
                            "-vf", "scale=360:-2", str(destino)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if not destino.exists():
            raise HTTPException(404)
        return FileResponse(destino, headers={"Cache-Control": "no-cache"})

    @app.get("/arquivos/{nome}/{caminho_rel:path}")
    def arquivo(nome: str, caminho_rel: str):
        p = pasta_projeto(nome)
        alvo = (p / caminho_rel).resolve()
        if p not in alvo.parents or not alvo.is_file():
            raise HTTPException(404)
        return FileResponse(alvo)

    @app.get("/api/atualizacao")
    def ver_atualizacao():
        """Há versão nova no GitHub? Só consulta, não muda nada."""
        from .. import atualizacao
        return atualizacao.verificar()

    @app.post("/api/atualizacao")
    def fazer_atualizacao():
        if trabalho.estado == "rodando":
            raise HTTPException(409, "Espere o trabalho atual terminar antes de atualizar.")
        from .. import atualizacao
        return atualizacao.atualizar()

    @app.post("/api/reiniciar")
    def reiniciar():
        if trabalho.estado == "rodando":
            raise HTTPException(409, "Espere o trabalho atual terminar antes de reiniciar.")
        from .. import atualizacao
        atualizacao.reiniciar()
        threading.Timer(1.5, lambda: os._exit(0)).start()  # fecha esta janela depois de abrir a nova
        return {"ok": True}

    @app.post("/api/relatorio")
    def relatorio(dados: Optional[dict] = None):
        """Relatar um problema: junta registros, configurações e o Verificar o PC num .zip e mostra a pasta."""
        from .. import relatorio as R
        extra = {"trabalho.json": trabalho.resumo()}
        try:
            extra["verificar_o_pc.json"] = verificacao()
        except Exception as e:  # noqa: BLE001
            extra["verificar_o_pc.json"] = {"erro": str(e)}
        trabalhos = pasta_saida() / ".trabalhos.json"
        if trabalhos.exists():
            try:
                extra["trabalhos_interrompidos.json"] = json.loads(trabalhos.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        arq = R.criar(pasta_saida() / "_relatorios", extra, str((dados or {}).get("descricao") or "")[:4000])
        abrir_no_explorer(arq.parent)
        return {"arquivo": str(arq), "nome": arq.name}

    @app.post("/api/abrir-link")
    def abrir_link(dados: dict):
        """Abre no navegador do sistema (a janela do app não sai do DoomResume). Só links do GitHub."""
        url = str(dados.get("url") or "")
        if not url.startswith("https://github.com/"):
            raise HTTPException(400, "Link não permitido.")
        import webbrowser
        webbrowser.open(url)
        return {"ok": True}

    @app.post("/api/abrir-pasta")
    def abrir_pasta(ab: Abrir):
        alvo = pasta_saida()
        if ab.recurso in ("gameplay", "musica", "imagens"):
            cfg = carregar()
            alvo = caminho({"gameplay": cfg.fundo.pasta, "musica": cfg.musica.pasta, "imagens": cfg.imagens.pasta}[ab.recurso])
        elif ab.projeto:
            alvo = pasta_projeto(ab.projeto) / "videos"
            if not alvo.is_dir():
                alvo = alvo.parent
        abrir_no_explorer(alvo)
        return {"ok": True}

    # ---- conferir o roteiro contra o material (o que o modelo pode ter inventado)
    @app.post("/api/projetos/{nome}/checagem")
    def checagem(nome: str, dados: dict):
        from .. import checagem as C
        p = pasta_projeto(nome)
        arq = p / "texto.txt"
        if not arq.exists():
            raise HTTPException(400, "O texto do material ainda não foi lido. Escreva os roteiros primeiro.")
        falas = [str(f) for f in (dados.get("falas") or [])][:200]
        return {"falas": C.conferir(falas, arq.read_text(encoding="utf-8", errors="ignore"))}

    # ---- postar no TikTok / Reels / Shorts: legenda do post e exportação
    def _fixas() -> str:
        return str((carregar().get("postar") or {}).get("hashtags") or "")

    @app.get("/api/projetos/{nome}/post/{n}")
    def ver_post(nome: str, n: int):
        from .. import postagem
        texto, editada = postagem.ler_legenda(pasta_projeto(nome), n, _fixas())
        return {"texto": texto, "editada": editada, "limite": postagem.LIMITE,
                "padrao": postagem.legenda_padrao(pasta_projeto(nome), n, _fixas())}

    @app.put("/api/projetos/{nome}/post/{n}")
    def salvar_post(nome: str, n: int, dados: dict):
        from .. import postagem
        postagem.salvar_legenda(pasta_projeto(nome), n, str(dados.get("texto") or ""))
        return {"ok": True}

    @app.post("/api/projetos/{nome}/exportar")
    def exportar(nome: str, dados: Optional[dict] = None):
        from .. import postagem
        dados = dados or {}
        eps = [int(e) for e in (dados.get("episodios") or [])] or None
        destino, feitos = postagem.exportar(pasta_projeto(nome), eps, _fixas())
        if not feitos:
            raise HTTPException(400, "Nenhum vídeo pronto para exportar ainda.")
        if dados.get("abrir", True):
            abrir_no_explorer(destino)
        return {"pasta": str(destino), "videos": feitos}

    @app.post("/api/voz/amostra")
    def amostra(a: Amostra):
        """Uma frase curta com a voz escolhida, pelo mesmo motor de narração dos vídeos."""
        import hashlib

        texto = (a.texto or "Fala galera! Hoje você vai aprender esse assunto em um minuto, "
                 "sem enrolação nenhuma.").strip()[:300]
        cfg = carregar({"narracao": {"voz": a.voz, "velocidade": float(a.velocidade),
                                     **({"emocao": a.emocao} if a.emocao else {})}})
        chave = hashlib.sha1(f"{cfg.narracao.motor}|{a.voz}|{a.velocidade:.2f}|{a.emocao}|{texto}".encode()).hexdigest()[:16]
        pasta = RECURSOS / "modelos" / "amostras"
        arq = pasta / f"{chave}.wav"
        if not arq.exists():
            if trabalho.estado == "rodando":
                raise HTTPException(409, "Espere o trabalho atual terminar para ouvir uma voz nova.")
            if not trava_amostra.acquire(blocking=False):
                raise HTTPException(409, "Já tem uma amostra sendo gerada. Espere ela tocar.")
            try:
                import soundfile as sf

                from ..tts import acelerar, criar_motor
                V = _modulo("vozes")
                if cfg.narracao.motor == "qwen" and V is not None:
                    _exigir_motor(V)
                    # O banco guarda a voz na velocidade natural; aqui ela sai na velocidade do vídeo.
                    audio, taxa = sf.read(V.amostra(a.voz, texto, a.emocao or None, cfg=cfg), dtype="float32")
                    if abs(float(a.velocidade) - 1.0) > 0.01:
                        audio = acelerar(audio, taxa, float(a.velocidade))
                else:
                    motor = criar_motor(cfg)
                    try:
                        audio, taxa = motor.falar(texto), motor.taxa
                    finally:
                        motor.liberar()
                pasta.mkdir(parents=True, exist_ok=True)
                sf.write(arq, audio, taxa)
            except HTTPException:
                raise
            except Exception as e:  # noqa: BLE001 - a mensagem vai para a tela em vez de "Erro 500"
                raise HTTPException(500, f"Não deu para gerar a amostra: {str(e) or e.__class__.__name__}") from e
            finally:
                trava_amostra.release()
        return FileResponse(arq, media_type="audio/wav")

    @app.post("/api/preferencias")
    def preferencias(op: Opcoes):
        """Guarda escolhas feitas fora da tela Novo (ex. "Usar" uma voz na página Vozes)."""
        salvar_preferencias(op)
        return {"ok": True}

    @app.post("/api/projetos/{nome}/ocultar")
    def ocultar_projeto(nome: str, dados: Optional[dict] = None):
        """Tira (ou põe de volta, com {"oculto": false}) o material da lista Recentes, sem apagar nada."""
        p = pasta_projeto(nome)
        marca = p / ".oculto"
        if dados is not None and dados.get("oculto") is False:
            marca.unlink(missing_ok=True)
        else:
            marca.write_text("", encoding="utf-8")
        return {"ok": True}

    @app.delete("/api/projetos/{nome}")
    def apagar_projeto(nome: str):
        p = pasta_projeto(nome)
        if trabalho.estado == "rodando" and trabalho.projeto == nome:
            raise HTTPException(409, "Esse projeto está gerando agora.")
        trabalho.tirar_da_fila(projeto=nome)
        shutil.rmtree(p)
        return {"ok": True}

    # ---- personalidades
    @app.get("/api/personalidades")
    def personalidades():
        P = _modulo("personalidades")
        if P is None:
            return {"disponivel": False}
        cat = P.catalogo_tracos()
        emocoes = getattr(P, "catalogo_emocoes", None)
        return {
            "disponivel": True,
            "grupos": normalizar_grupos(cat),
            "emocoes": normalizar_grupos([{"nome": "", "tracos": emocoes()}])[0]["tracos"] if callable(emocoes) else None,
            "prontos": [para_dict(p) for p in P.perfis_prontos()],
            "meus": [para_dict(p) for p in P.perfis_usuario()],
        }

    @app.post("/api/personalidades/previa")
    def previa_personalidade(perfil: dict):
        P = _modulo("personalidades")
        if P is None:
            raise HTTPException(501, "Personalidades não instaladas")
        return compilado(P, perfil)

    @app.put("/api/personalidades")
    def salvar_personalidade(perfil: dict):
        P = _modulo("personalidades")
        if P is None:
            raise HTTPException(501, "Personalidades não instaladas")
        if not str(perfil.get("nome", "")).strip():
            raise HTTPException(400, "Dê um nome ao perfil.")
        if not perfil.get("id"):
            gerar = getattr(P, "gerar_id", None)
            base = gerar(perfil["nome"]) if gerar else slug(perfil["nome"]).lower().replace(" ", "_") or "perfil"
            existentes = {para_dict(p).get("id") for p in [*P.perfis_prontos(), *P.perfis_usuario()]}
            perfil["id"], n = base, 2
            while perfil["id"] in existentes:
                perfil["id"], n = f"{base}_{n}", n + 1
        try:
            salvo = P.salvar_perfil(para_perfil(P, perfil))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return para_dict(salvo) if salvo is not None else perfil

    @app.delete("/api/personalidades/{pid}")
    def apagar_personalidade(pid: str):
        P = _modulo("personalidades")
        if P is None:
            raise HTTPException(501, "Personalidades não instaladas")
        P.remover_perfil(pid)
        return {"ok": True}

    # ---- vozes
    @app.get("/api/vozes")
    def vozes(idioma: str = ""):
        V = _modulo("vozes")
        if V is None:
            return {"disponivel": False, "vozes": []}
        from ..idiomas import codigo
        cfg = carregar()
        cod = codigo(idioma or ler_preferencias().get("idioma") or cfg)
        try:
            lista = V.catalogo(cod)
        except TypeError:  # módulo de vozes antigo
            lista = V.catalogo()
        motor = None
        I = _modulo("instalacao")
        if I is not None:
            try:
                motor = I.estado(cfg)
            except Exception as e:  # noqa: BLE001 - a página abre mesmo assim
                motor = {"erro": str(e)}
        return {"disponivel": True, "vozes": [info_voz(v) for v in lista], "ativa": cfg.narracao.voz,
                "motor": motor, "idioma": cod}

    def _exigir_motor(V):
        try:
            V.exigir_motor()
        except RuntimeError as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/vozes/instalar-motor")
    def instalar_motor():
        """Fecha o DoomResume e instala o motor de vozes numa janela própria (o pip não troca
        arquivos que o programa aberto está usando). A janela abre o DoomResume de novo no fim."""
        if trabalho.estado == "rodando":
            raise HTTPException(409, "Espere o trabalho atual terminar antes de instalar.")
        from .. import instalacao
        instalacao.abrir_janela_de_instalacao(esperar_pid=os.getpid(), reabrir=True)
        threading.Timer(1.5, lambda: os._exit(0)).start()
        return {"ok": True}

    @app.get("/api/vozes/{nome}/referencia")
    def referencia_voz(nome: str):
        V = _modulo("vozes")
        try:
            v = V and V.obter(nome)
        except Exception:  # noqa: BLE001 - voz que não existe
            v = None
        arq = v and (getattr(v, "arquivo", None) or para_dict(v).get("arquivo"))
        if not arq or not Path(arq).is_file():
            raise HTTPException(404)
        return FileResponse(arq)

    def _gpu_livre():
        if trabalho.estado == "rodando":
            raise HTTPException(409, "Espere o trabalho atual terminar: a placa de vídeo está ocupada.")

    @app.post("/api/vozes/criar")
    def criar_voz(dados: dict):
        V = _modulo("vozes")
        if V is None:
            raise HTTPException(501, "Banco de vozes não instalado")
        nome = re.sub(r"[^a-z0-9_]+", "_", slug(str(dados.get("nome", ""))).lower()).strip("_")
        descricao = str(dados.get("descricao", "")).strip()
        if not nome or not descricao:
            raise HTTPException(400, "Preencha o nome e a descrição da voz.")
        _gpu_livre()
        _exigir_motor(V)
        with trava_amostra:
            cfg = cfg_com_idioma()
            from ..idiomas import PADRAO, codigo, sufixo
            cod = codigo(cfg)
            if cod != PADRAO and not nome.endswith(sufixo(cod)):
                nome += sufixo(cod)  # a voz vale para o idioma em uso
            v = V.criar_por_descricao(nome, descricao, descricao=descricao[:120], cfg=cfg, idioma=cod)
        return info_voz(v) if v is not None else {"nome": nome}

    @app.post("/api/vozes/clonar")
    async def clonar_voz(request: Request):
        V = _modulo("vozes")
        if V is None:
            raise HTTPException(501, "Banco de vozes não instalado")
        nome = re.sub(r"[^a-z0-9_]+", "_", slug(unquote(request.headers.get("x-nome", ""))).lower()).strip("_")
        ext = Path(unquote(request.headers.get("x-arquivo", "a.wav"))).suffix.lower() or ".wav"
        if not nome:
            raise HTTPException(400, "Dê um nome para a voz.")
        if ext not in EXT_AUDIO:
            raise HTTPException(400, "Use um áudio WAV, MP3, M4A, OGG ou FLAC.")
        _gpu_livre()
        _exigir_motor(V)
        dados = await request.body()
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / f"gravacao{ext}"
            arq.write_bytes(dados)

            def clonar():
                with trava_amostra:
                    return V.clonar_gravacao(nome, arq, cfg=cfg_com_idioma())
            import anyio
            v = await anyio.to_thread.run_sync(clonar)
        return info_voz(v) if v is not None else {"nome": nome}

    @app.post("/api/vozes/{nome}/refazer")
    def refazer_voz(nome: str):
        V = _modulo("vozes")
        if V is None:
            raise HTTPException(501, "Banco de vozes não instalado")
        _gpu_livre()
        try:
            v = V.obter(nome)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(404, "Voz não encontrada") from e
        if v.origem == "gravacao":
            raise HTTPException(400, "Voz clonada de gravação: para refazer, clone de novo com outro áudio.")
        _exigir_motor(V)
        with trava_amostra:
            v = V.criar_por_descricao(v.nome, v.instrucao or v.descricao, v.descricao, v.genero, v.tags,
                                      cfg=carregar(), texto=V._texto_ref(v),
                                      guardar_no_catalogo=False, idioma=getattr(v, "idioma", ""))
        return info_voz(v)

    @app.post("/api/vozes/criar-catalogo")
    def criar_catalogo(dados: dict | None = None):
        """Baixa os dois modelos de voz (só na primeira vez) e cria as vozes do catálogo que ainda não
        existem (ou só as de "nomes"; com "refazer", recria mesmo as prontas). Demora: roda como
        trabalho, com o andamento na tela Gerando."""
        dados = dados or {}
        nomes = [str(x) for x in (dados.get("nomes") or []) if str(x).strip()] or None
        refazer = bool(dados.get("refazer"))
        from ..idiomas import codigo
        idioma = codigo(dados.get("idioma") or ler_preferencias().get("idioma") or carregar())
        V = _modulo("vozes")
        if V is None:
            raise HTTPException(501, "Banco de vozes não instalado")
        _exigir_motor(V)
        if trava_amostra.locked():
            raise HTTPException(409, "Espere a amostra de voz terminar: a placa de vídeo está ocupada.")
        from .. import instalacao

        def alvo():
            cfg = carregar()
            n = cfg.narracao
            trabalho.etapa_atual = "modelos"
            V.liberar_llm(cfg)
            for repo, nome in ((n.qwen_design, "o modelo que cria as vozes"), (n.qwen_modelo, "o modelo que narra")):
                def progresso(feito, total, nome=nome):
                    trabalho.detalhe = (f"{nome[2:]}: {instalacao.gb(feito)} de {instalacao.gb(total)} GB"
                                        if total else f"{nome[2:]}: {instalacao.gb(feito)} GB")
                instalacao.baixar_modelo(repo, nome, log=trabalho.registrar, progresso=progresso)
            trabalho.feitas.append("modelos")
            trabalho.etapa_atual, trabalho.detalhe = "vozes", ""

            def log(msg: str) -> None:
                m = re.match(r"\[(\d+)/(\d+)\]", msg.strip())
                if m:
                    trabalho.detalhe = f"voz {m.group(1)} de {m.group(2)}"
                trabalho.registrar(msg)

            V.criar_do_catalogo(nomes=nomes, refazer=refazer, cfg=cfg, log=log, idioma=idioma)

        trabalho.iniciar("", "vozes", alvo, fila=bool(dados.get("fila")), pedido={"rota": "vozes", "projeto": "", "tipo": "vozes",
                                                     "dados": {"nomes": nomes, "refazer": refazer, "idioma": idioma}})
        return trabalho.resumo()

    @app.delete("/api/vozes/{nome}")
    def apagar_voz(nome: str):
        V = _modulo("vozes")
        if V is None:
            raise HTTPException(501, "Banco de vozes não instalado")
        V.remover(nome)
        return {"ok": True}

    # ---- estilos e favoritos (tela Novo)
    @app.get("/api/favoritos")
    def ver_favoritos():
        from .. import favoritos as F
        cfg = carregar()
        pref = ler_preferencias()
        lista = F.ler(voz=pref.get("voz") or cfg.narracao.voz,
                      velocidade=float(pref.get("velocidade") or cfg.narracao.velocidade))
        return {"favoritos": lista, "estilos": F.estilos()}

    @app.put("/api/favoritos")
    def salvar_favoritos(dados: dict):
        from .. import favoritos as F
        try:
            return {"favoritos": F.salvar(dados.get("favoritos"))}
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.put("/api/estilos")
    def salvar_estilo(dados: dict):
        from .. import favoritos as F
        try:
            return F.salvar_estilo(str(dados.get("nome", "")), str(dados.get("texto", "")), str(dados.get("id") or ""),
                                  novo=not dados.get("id"))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.delete("/api/estilos/{eid}")
    def apagar_estilo(eid: str):
        from .. import favoritos as F
        em_uso = [f["nome"] for f in F.ler() if f and f["estilo"] == eid]
        if em_uso and not any(e["id"] == eid and e["origem"] == "editado" for e in F.estilos()):
            raise HTTPException(409, f"Esse estilo está no favorito {', '.join(em_uso)}. Troque o estilo do favorito antes.")
        F.apagar_estilo(eid)
        return {"ok": True}

    # ---- imagens das palavras-chave (tela Roteiros > Imagens)
    def pasta_imagens() -> Path:
        return caminho(carregar().imagens.pasta)

    @app.get("/api/imagens")
    def listar_imagens():
        from ..montagem import EXT_IMG
        pasta = pasta_imagens()
        nomes = sorted(p.name for p in pasta.iterdir() if p.suffix.lower() in EXT_IMG) if pasta.is_dir() else []
        return {"pasta": str(pasta), "imagens": [{"nome": n, "url": f"/api/imagens/arquivo/{n}"} for n in nomes]}

    @app.get("/api/imagens/arquivo/{nome}")
    def arquivo_imagem(nome: str):
        pasta = pasta_imagens().resolve()
        alvo = (pasta / nome).resolve()
        if alvo.parent != pasta or not alvo.is_file():
            raise HTTPException(404)
        return FileResponse(alvo, headers={"Cache-Control": "no-cache"})

    @app.post("/api/imagens/achar")
    def achar_imagens(dados: dict):
        """Para cada palavra-chave: as imagens que o vídeo pode usar (a primeira é a que aparece na prévia)."""
        from ..figuras import arquivo_da_chave, chave_de_figura
        from ..montagem import imagens_da_chave
        pasta = pasta_imagens()
        projeto = str(dados.get("projeto") or "")
        out = {}
        for chave in dict.fromkeys(str(c) for c in (dados.get("chaves") or []) if str(c).strip()):
            if chave_de_figura(chave):  # fig2 = imagem tirada do material deste projeto
                try:
                    fig = arquivo_da_chave(chave, pasta_projeto(projeto)) if projeto else None
                except HTTPException:
                    fig = None
                out[chave] = [f"/api/projetos/{quote(projeto)}/figuras/{fig.name}"] if fig else []
                continue
            achadas = imagens_da_chave(chave, pasta)
            out[chave] = [f"/api/imagens/arquivo/{p.name}" for p in achadas[:6]]
        return out

    @app.post("/api/imagens")
    async def enviar_imagem(request: Request):
        """Guarda uma imagem em recursos/imagens com o nome da palavra-chave (ex. chocado.png)."""
        from ..alinhamento import normalizar
        from ..montagem import EXT_IMG
        ext = Path(unquote(request.headers.get("x-arquivo", ""))).suffix.lower()
        if ext not in EXT_IMG:
            raise HTTPException(400, "Use uma imagem PNG, JPG ou WEBP.")
        chave = normalizar(unquote(request.headers.get("x-chave", "")))
        if not chave:
            raise HTTPException(400, "Escreva a palavra-chave antes de escolher a imagem.")
        dados = await request.body()
        if not dados:
            raise HTTPException(400, "Arquivo vazio.")
        pasta = pasta_imagens()
        pasta.mkdir(parents=True, exist_ok=True)
        destino, n = pasta / f"{chave}{ext}", 2
        while destino.exists():  # outra imagem para a mesma chave: o vídeo sorteia entre elas
            destino, n = pasta / f"{chave}_{n}{ext}", n + 1
        destino.write_bytes(dados)
        return {"nome": destino.name, "url": f"/api/imagens/arquivo/{destino.name}"}

    # ---- biblioteca de gameplay, músicas e imagens
    def _tipo(tipo: str) -> str:
        from .. import biblioteca as B
        if tipo not in B.TIPOS:
            raise HTTPException(404)
        return tipo

    def _arquivo_da_biblioteca(tipo: str, nome: str) -> Path:
        from .. import biblioteca as B
        p = B.pasta(carregar(), _tipo(tipo)).resolve()
        alvo = (p / nome).resolve()
        if alvo.parent != p or not alvo.is_file():
            raise HTTPException(404)
        return alvo

    @app.get("/api/biblioteca/{tipo}")
    def ver_biblioteca(tipo: str):
        from .. import biblioteca as B
        cfg = carregar()
        return {"pasta": str(B.pasta(cfg, _tipo(tipo))), "itens": B.listar(cfg, tipo)}

    @app.get("/api/biblioteca/{tipo}/arquivo/{nome}")
    def arquivo_biblioteca(tipo: str, nome: str):
        return FileResponse(_arquivo_da_biblioteca(tipo, nome))

    @app.get("/api/biblioteca/gameplay/miniatura/{nome}")
    def miniatura_gameplay(nome: str):
        from .. import biblioteca as B
        m = B.miniatura(_arquivo_da_biblioteca("gameplay", nome))
        if m is None:
            raise HTTPException(404)
        return FileResponse(m, headers={"Cache-Control": "no-cache"})

    @app.post("/api/biblioteca/{tipo}/ligar")
    def ligar_biblioteca(tipo: str, dados: dict):
        from .. import biblioteca as B
        nome = _arquivo_da_biblioteca(tipo, str(dados.get("nome", ""))).name
        B.ligar(tipo, nome, bool(dados.get("ligado")))
        return {"ok": True}

    @app.delete("/api/biblioteca/{tipo}/{nome}")
    def apagar_biblioteca(tipo: str, nome: str):
        from .. import biblioteca as B
        _arquivo_da_biblioteca(tipo, nome)
        if trabalho.estado == "rodando" and tipo != "imagens":
            raise HTTPException(409, "Espere o trabalho atual terminar: ele pode estar usando esse arquivo.")
        B.apagar(carregar(), tipo, nome)
        return {"ok": True}

    @app.post("/api/biblioteca/{tipo}")
    async def enviar_biblioteca(tipo: str, request: Request):
        """Adiciona um arquivo (vídeos de gameplay podem ter centenas de MB: grava aos pedaços)."""
        from .. import biblioteca as B
        nome = Path(unquote(request.headers.get("x-arquivo", ""))).name
        if Path(nome).suffix.lower() not in B.TIPOS[_tipo(tipo)]:
            raise HTTPException(400, "Formato não aceito aqui. Use " + ", ".join(sorted(B.TIPOS[tipo])) + ".")
        p = B.pasta(carregar(), tipo)
        p.mkdir(parents=True, exist_ok=True)
        destino = B.nome_livre(p, nome)
        parcial = destino.with_name(destino.name + ".parcial")
        try:
            with open(parcial, "wb") as f:
                async for pedaco in request.stream():
                    f.write(pedaco)
            if parcial.stat().st_size == 0:
                raise HTTPException(400, "Arquivo vazio.")
            parcial.rename(destino)
        finally:
            parcial.unlink(missing_ok=True)
        return {"nome": destino.name}

    app.mount("/", StaticFiles(directory=WEB), name="web")
    return app
