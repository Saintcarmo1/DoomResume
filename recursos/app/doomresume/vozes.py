"""Banco de vozes do DoomResume.

Cada voz é uma pasta em `recursos/vozes/<nome>/` com:
  - referencia.wav : 5 a 20 segundos de fala (é o que o modelo clona)
  - voz.yaml       : descrição, texto falado na referência, origem, gênero e tags

As vozes nascem de dois jeitos (veja `recursos/app/criar_vozes.py`):
  - design: o Qwen3-TTS VoiceDesign cria a voz a partir de uma descrição em texto
    (as do `recursos/vozes/catalogo.yaml` e as que você inventar);
  - gravacao: você grava ou fornece um áudio e o programa transcreve e guarda.

Na hora de narrar, o motor `qwen` clona a voz escolhida a partir da referência.
A interface usa `listar()` para mostrar o banco.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

from .config import RECURSOS

BANCO = RECURSOS / "vozes"
CATALOGO = BANCO / "catalogo.yaml"
MINHAS = BANCO / "minhas.yaml"  # descrições criadas por você com --nova

# A referência define o sotaque de tudo que a voz fala depois (o clone copia o jeito de falar dela).
# Por isso o texto é cheio de marcas que só existem no português do Brasil: "cê", "tá", "tô",
# gerúndio ("tô falando", em Portugal seria "estou a falar"), "a gente", "né", "legal", "cara".
TEXTO_REFERENCIA_PADRAO = (
    "Cara, cê não vai acreditar no que eu tô descobrindo hoje, sério. A gente acha que é difícil, "
    "né, mas tá tudo ligado. Então presta atenção que eu vou te explicar rapidinho, beleza? Vai ser legal demais."
)
# Sobe quando o jeito de criar as vozes muda: as vozes criadas antes aparecem como "para atualizar".
# 2 = sotaque brasileiro forçado (as da versão 1 saíam com sotaque de Portugal).
VERSAO_VOZES = 2


@dataclass
class Voz:
    nome: str
    descricao: str = ""            # resumo em português, para você e para a interface
    instrucao: str = ""            # descrição usada pelo VoiceDesign (pode ser em inglês)
    texto_referencia: str = ""     # o que é falado em referencia.wav
    origem: str = "design"         # design | gravacao
    genero: str = ""               # masculina | feminina | neutra
    tags: list[str] = field(default_factory=list)
    versao: int = 0                # VERSAO_VOZES de quando foi criada (só vozes por descrição)
    idioma: str = ""               # código do idioma (idiomas.py); "" = português do Brasil

    @property
    def pasta(self) -> Path:
        return BANCO / self.nome

    @property
    def arquivo(self) -> Path:
        return self.pasta / "referencia.wav"

    @property
    def pronta(self) -> bool:
        return self.arquivo.exists() and (self.pasta / "voz.yaml").exists()

    @property
    def desatualizada(self) -> bool:
        """Criada por descrição numa versão antiga (ex.: com sotaque de Portugal): dá para recriar."""
        if self.origem != "design" or not self.pronta:
            return False
        try:
            salva = yaml.safe_load((self.pasta / "voz.yaml").read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            return False
        return int(salva.get("versao") or 0) < VERSAO_VOZES


def nome_valido(nome: str) -> str:
    nome = unicodedata.normalize("NFKD", nome.lower())
    nome = "".join(c for c in nome if not unicodedata.combining(c))
    nome = re.sub(r"[^a-z0-9]+", "_", nome).strip("_")
    if not nome:
        raise ValueError("Nome de voz vazio")
    return nome


def _ler_lista(arq: Path) -> list[Voz]:
    if not arq.exists():
        return []
    dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
    return [Voz(**{k: v for k, v in d.items() if k in Voz.__dataclass_fields__})
            for d in dados.get("vozes", [])]


def catalogo(idioma: str | None = None) -> list[Voz]:
    """Todas as vozes descritas (catálogo padrão + as suas), prontas ou não. Com `idioma`, só as
    daquele idioma: num idioma que não é o padrão, cada voz do catálogo ganha a sua versão
    (narrador_animado -> narrador_animado_en_us), com o texto de referência e o sotaque de lá."""
    from .idiomas import PADRAO, codigo, info, voz_no_idioma
    vistas, out = set(), []
    for v in _ler_lista(CATALOGO) + _ler_lista(MINHAS):
        if v.nome not in vistas:
            vistas.add(v.nome)
            out.append(v)
    if idioma is None:
        return out
    cod = codigo(idioma)
    if cod == PADRAO:
        return [v for v in out if codigo(v.idioma or None) == PADRAO]
    proprias = [v for v in out if v.idioma == cod]
    nomes = {v.nome for v in proprias}
    variantes = [Voz(nome=voz_no_idioma(v.nome, cod), descricao=v.descricao, instrucao=v.instrucao,
                     texto_referencia=info(cod)["texto_ref"], origem="design", genero=v.genero,
                     tags=list(v.tags), idioma=cod)
                 for v in out if v.origem == "design" and not v.idioma and (v.instrucao or v.descricao)]
    gravadas = [v for v in listar() if v.idioma == cod and v.nome not in nomes]
    return [v for v in variantes if v.nome not in nomes] + proprias + gravadas


def adicionar_ao_catalogo(voz: Voz) -> None:
    dados = yaml.safe_load(MINHAS.read_text(encoding="utf-8")) if MINHAS.exists() else None
    dados = dados or {"vozes": []}
    dados["vozes"] = [d for d in dados["vozes"] if d.get("nome") != voz.nome]
    dados["vozes"].append({k: v for k, v in asdict(voz).items() if v not in ("", [])})
    MINHAS.parent.mkdir(parents=True, exist_ok=True)
    MINHAS.write_text(yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")


def listar() -> list[Voz]:
    """Vozes prontas para usar (com referencia.wav)."""
    out = []
    if BANCO.exists():
        for pasta in sorted(p for p in BANCO.iterdir() if p.is_dir()):
            meta = pasta / "voz.yaml"
            if meta.exists() and (pasta / "referencia.wav").exists():
                d = yaml.safe_load(meta.read_text(encoding="utf-8")) or {}
                d["nome"] = pasta.name
                out.append(Voz(**{k: v for k, v in d.items() if k in Voz.__dataclass_fields__}))
    return out


def obter(nome: str) -> Voz:
    for v in listar():
        if v.nome == nome:
            return v
    prontas = ", ".join(v.nome for v in listar()) or "nenhuma"
    raise FileNotFoundError(
        f"A voz '{nome}' não está no banco. Vozes prontas: {prontas}.\n"
        f"Crie as vozes do catálogo na página Vozes da interface ou com: python recursos\\app\\criar_vozes.py")


def salvar(voz: Voz, audio: np.ndarray, taxa: int) -> Voz:
    voz.pasta.mkdir(parents=True, exist_ok=True)
    sf.write(voz.arquivo, np.asarray(audio, dtype=np.float32).reshape(-1), taxa)
    meta = {k: v for k, v in asdict(voz).items() if k != "nome" and v not in ("", [])}
    (voz.pasta / "voz.yaml").write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False),
                                        encoding="utf-8")
    return voz


def remover(nome: str) -> None:
    pasta = BANCO / nome
    if pasta.exists():
        shutil.rmtree(pasta)


def preparar_gravacao(arquivo: Path, max_segundos: float = 20.0) -> tuple[np.ndarray, int]:
    """Converte qualquer áudio/vídeo (mp3, m4a, ogg do WhatsApp, mp4...) em wav mono 24 kHz,
    tira silêncio das pontas e corta em até `max_segundos`."""
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / "ref.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(arquivo), "-vn", "-ac", "1", "-ar", "24000",
             "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                    "loudnorm=I=-18:TP=-2",
             "-t", f"{max_segundos}", str(saida)],
            check=True)
        audio, taxa = sf.read(saida, dtype="float32")
    if len(audio) < taxa * 3:
        raise ValueError("A gravação ficou com menos de 3 segundos de fala. Use 8 a 20 segundos.")
    return audio, taxa


# ---------------------------------------------------------------------------
# Criação de vozes (usado pelo criar_vozes.py e pela interface; tudo bloqueia, rode em thread)
# ---------------------------------------------------------------------------

class MotorNaoInstalado(RuntimeError):
    pass


def exigir_motor() -> None:
    from . import instalacao
    if not instalacao.motor_instalado():
        raise MotorNaoInstalado("O motor de vozes (Qwen3-TTS) ainda não está instalado. Na página Vozes, "
                                "clique em \"Instalar motor de vozes\" (ou rode: python -m doomresume.instalacao).")


def liberar_llm(cfg) -> None:
    """Tira o modelo de texto do Ollama da placa de vídeo (ele fica uns minutos carregado depois
    dos roteiros e não sobraria memória para o modelo de voz)."""
    try:
        from .llm import Ollama
        r = cfg["roteiro"]
        Ollama(r["url"], r["modelo"]).liberar_vram()
    except Exception:  # noqa: BLE001 - Ollama fechado: já está livre
        pass


def _projetista(cfg, log=print):
    from . import instalacao
    from .tts.qwen_tts import ProjetistaQwen
    exigir_motor()
    repo = cfg["narracao"]["qwen_design"]
    liberar_llm(cfg)
    instalacao.baixar_modelo(repo, "o modelo que cria as vozes", log=log)
    log("Carregando o modelo que cria as vozes...")
    return ProjetistaQwen(repo, cfg["narracao"].get("design_dispositivo") or cfg["narracao"]["dispositivo"])


def _cfg(cfg=None):
    if cfg is None:
        from .config import carregar
        cfg = carregar()
    return cfg


def criar_por_descricao(nome: str, instrucao: str, descricao: str = "", genero: str = "",
                        tags: list[str] | None = None, cfg=None, projetista=None,
                        texto: str | None = None, guardar_no_catalogo: bool = True,
                        log=print, idioma: str = "") -> Voz:
    """Cria (ou recria) uma voz a partir de uma descrição. Cada vez sai um timbre um pouco
    diferente: se não gostar, é só refazer."""
    from .idiomas import PADRAO, codigo, info
    idioma = "" if codigo(idioma or None) == PADRAO else codigo(idioma)
    texto = texto or info(idioma or None)["texto_ref"]
    voz = Voz(nome=nome_valido(nome), descricao=descricao or instrucao[:80], instrucao=instrucao,
              texto_referencia=texto, origem="design", genero=genero, tags=list(tags or []),
              versao=VERSAO_VOZES, idioma=idioma)
    if guardar_no_catalogo and voz.nome not in {v.nome for v in _ler_lista(CATALOGO)}:
        adicionar_ao_catalogo(voz)
    proprio = projetista is None
    projetista = projetista or _projetista(_cfg(cfg))
    try:
        log(f"  criando voz '{voz.nome}'...")
        audio, sr = projetista.projetar(texto, instrucao, idioma or None)
        if voz.pasta.exists():
            shutil.rmtree(voz.pasta)  # some com estilos/amostras da versão antiga
        return salvar(voz, audio, sr)
    finally:
        if proprio:
            projetista.liberar()


def criar_do_catalogo(nomes: list[str] | None = None, refazer: bool = False, cfg=None,
                      projetista=None, log=print, idioma: str | None = None) -> list[Voz]:
    alvo = [v for v in catalogo(idioma)
            if (not nomes or v.nome in nomes) and v.origem != "gravacao" and (v.instrucao or v.descricao)
            and (refazer or not v.pronta or v.desatualizada)]
    if not alvo:
        log("Todas as vozes do catálogo já existem.")
        return []
    proprio = projetista is None
    if proprio:
        projetista = _projetista(_cfg(cfg), log)
    feitas = []
    try:
        for i, v in enumerate(alvo, 1):
            log(f"[{i}/{len(alvo)}] {v.nome}: {v.descricao}")
            feitas.append(criar_por_descricao(
                v.nome, v.instrucao or v.descricao, v.descricao, v.genero, v.tags, projetista=projetista,
                texto=_texto_ref(v), guardar_no_catalogo=False,
                log=lambda *_: None, idioma=v.idioma))
    finally:
        if proprio:
            projetista.liberar()
    return feitas


def clonar_gravacao(nome: str, arquivo: str | Path, texto: str | None = None, descricao: str = "",
                    genero: str = "", tags: list[str] | None = None, cfg=None, log=print) -> Voz:
    """Registra uma voz a partir de uma gravação (8 a 20 s de fala limpa, sem música).
    Só use vozes de quem autorizou."""
    from .idiomas import PADRAO, codigo, info
    cod = codigo(_cfg(cfg))  # a gravação vale para o idioma em uso (o sotaque é o de quem gravou)
    audio, sr = preparar_gravacao(Path(arquivo))
    voz = Voz(nome=nome_valido(nome), descricao=descricao or f"Gravação: {Path(arquivo).name}",
              origem="gravacao", genero=genero, tags=list(tags or ["gravacao"]),
              idioma="" if cod == PADRAO else cod)
    if voz.pasta.exists():
        shutil.rmtree(voz.pasta)
    salvar(voz, audio, sr)
    if not texto:
        log("  transcrevendo a gravação com o Whisper...")
        from .alinhamento import transcrever
        leg = _cfg(cfg)["legendas"]
        texto = transcrever(voz.arquivo, leg["whisper_modelo"], leg["dispositivo"], info(cod)["whisper"])
    voz.texto_referencia = texto.strip()
    return salvar(voz, audio, sr)


_TEXTO_REFERENCIA_V1 = (
    "Olha só, você não vai acreditar no que eu descobri hoje. Parece mentira, mas é a pura "
    "verdade, e o melhor: isso cai em todas as provas. Presta atenção que eu vou te explicar rapidinho."
)


def _texto_ref(v: Voz) -> str:
    """O texto da referência; o texto padrão antigo (que puxava o sotaque de Portugal) vira o novo."""
    from .idiomas import info
    t = (v.texto_referencia or "").strip()
    padrao = info(v.idioma or None)["texto_ref"]
    return padrao if not t or t == _TEXTO_REFERENCIA_V1 else t


def _hash(*partes: str) -> str:
    import hashlib
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()[:10]


def referencia_com_emocao(voz: Voz, emocao: str, cfg=None, projetista=None, log=print) -> tuple[Path, str]:
    """Referência da voz falando com a emoção pedida (gerada uma vez e guardada em estilos/).
    Só funciona para vozes criadas por descrição; nas gravadas devolve a referência original."""
    emocao = (emocao or "").strip()
    if not emocao:
        return voz.arquivo, voz.texto_referencia
    if voz.origem != "design" or not voz.instrucao:
        log(f"  a voz '{voz.nome}' é gravada: a emoção vai vir só do texto do roteiro")
        return voz.arquivo, voz.texto_referencia
    texto = _texto_ref(voz)
    arq = voz.pasta / "estilos" / f"{_hash(voz.instrucao, emocao, texto, str(VERSAO_VOZES))}.wav"
    if not arq.exists():
        log(f"  criando a versão '{emocao[:60]}' da voz {voz.nome} (só na primeira vez)...")
        proprio = projetista is None
        projetista = projetista or _projetista(_cfg(cfg), log)
        try:
            audio, sr = projetista.projetar(texto, f"{voz.instrucao} Speaking style: {emocao}.", voz.idioma or None)
        finally:
            if proprio:
                projetista.liberar()
        arq.parent.mkdir(parents=True, exist_ok=True)
        sf.write(arq, audio, sr)
        (arq.with_suffix(".txt")).write_text(emocao, encoding="utf-8")
    return arq, texto


AMOSTRA_PADRAO = "Mano, presta atenção que isso aqui vai cair na sua prova, e eu vou te explicar em trinta segundos."


def amostra(nome: str, texto: str | None = None, emocao: str | None = None, cfg=None, log=print) -> Path:
    """Gera (ou reaproveita) um wav curto com a voz falando `texto`. Devolve o caminho."""
    cfg = _cfg(cfg)
    voz = obter(nome)
    from .idiomas import info
    texto = texto or (AMOSTRA_PADRAO if not voz.idioma else info(voz.idioma)["amostra"])
    arq = voz.pasta / "amostras" / f"{_hash(texto, emocao or '', voz.texto_referencia)}.wav"
    if arq.exists():
        return arq
    from . import instalacao
    from .tts.qwen_tts import QwenTTS
    exigir_motor()
    liberar_llm(cfg)
    ref = referencia_com_emocao(voz, emocao or "", cfg, log=log)
    n = cfg["narracao"]
    instalacao.baixar_modelo(n["qwen_modelo"], "o modelo que narra", log=log)
    motor = QwenTTS(voz.nome, n["qwen_modelo"], n["dispositivo"], float(n["qwen_temperatura"]), referencia=ref)
    try:
        audio = motor.falar(texto)
    finally:
        motor.liberar()
    arq.parent.mkdir(parents=True, exist_ok=True)
    sf.write(arq, audio, motor.taxa)
    return arq
