"""Orquestra as etapas. Cada etapa salva o resultado em disco e é pulada se já existir,
então dá para editar um roteiro à mão (saida/<material>/roteiros/epXX.json) e rodar de novo."""
from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import asdict
from pathlib import Path

import numpy as np
import soundfile as sf

from . import figuras, idiomas, personalidades
from .alinhamento import criar_alinhador
from .config import Secao, caminho
from .legendas import gerar_ass
from .leitura import extrair_texto
from .modelos import Palavra, Roteiro, falas_do_quiz
from .montagem import montar
from .roteirista import Roteirista, ler_json, salvar_json
from .tts import (acelerar, assinatura_roteiro, criar_motor, criar_motor_b, fala_com_motor, narrar_roteiro,
                  precisa_renarrar_roteiro, usar_assinatura)
from .visuals import criar_provedor


def invalidar_episodio(pasta: Path, n: int) -> None:
    """O roteiro do episódio n mudou: a narração, as legendas e o vídeo dele precisam ser refeitos."""
    ep = pasta / f"ep{n:02d}"
    for nome in ("roteiro_tempos.json", "narracao.wav", "palavras.json", "legendas.ass"):
        (ep / nome).unlink(missing_ok=True)
    apagar_video(pasta, n)


def apagar_video(pasta: Path, n: int) -> None:
    for v in (pasta / "videos").glob(f"{n:02d} - *.mp4"):
        v.unlink(missing_ok=True)


def slug(txt: str, limite: int = 50) -> str:
    txt = unicodedata.normalize("NFKD", txt)
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = re.sub(r"[^\w\s-]", "", txt).strip()
    return re.sub(r"[\s_]+", " ", txt)[:limite].strip() or "video"


class Pipeline:
    def __init__(self, cfg: Secao, material: Path, refazer: str = "", so_episodios: set[int] | None = None):
        personalidades.aplicar_no_config(cfg)  # perfil -> personalidade, emoção, ritmo e voz
        idiomas.aplicar_no_config(cfg)  # vozes do idioma escolhido
        self.cfg = cfg
        self.material = material
        self.pasta = caminho(cfg.saida) / slug(material.stem)
        self.refazer = refazer
        self.so = so_episodios
        self.inicio = time.time()

    def log(self, msg: str) -> None:
        print(f"[{time.time() - self.inicio:6.1f}s] {msg}", flush=True)

    def _refazer(self, etapa: str) -> bool:
        ordem = ["roteiro", "narracao", "video"]
        if not self.refazer:
            return False
        if self.refazer == "tudo":
            return True
        return ordem.index(etapa) >= ordem.index(self.refazer)

    # ------------------------------------------------------------------
    def roteiros(self) -> list[Roteiro]:
        pasta_rot = self.pasta / "roteiros"
        plano_arq = self.pasta / "plano.json"
        refazer = self._refazer("roteiro")
        primeiro = pasta_rot / "ep01.json"
        if not refazer and primeiro.exists():
            from .idiomas import codigo, info
            try:
                antes = codigo(ler_json(primeiro).get("idioma") or None)
            except (OSError, ValueError):
                antes = codigo(self.cfg)
            if antes != codigo(self.cfg):  # trocou o idioma: os roteiros são escritos de novo no idioma novo
                self.log(f"Os roteiros estão em {info(antes)['nome']}: escrevendo de novo em {info(self.cfg)['nome']}.")
                refazer = True
        if not refazer and plano_arq.exists() and any(pasta_rot.glob("ep*.json")):
            plano = ler_json(plano_arq)
            n = len(plano["episodios"])
            if all((pasta_rot / f"ep{i + 1:02d}.json").exists() for i in range(n)):
                self.log(f"Usando {n} roteiro(s) já escritos em {pasta_rot}")
                return [Roteiro.de_dict(ler_json(pasta_rot / f"ep{i + 1:02d}.json")) for i in range(n)]

        escritor = Roteirista(self.cfg, self.log)
        escritor.llm.verificar()
        if refazer:
            # Roteiros novos: as narrações e vídeos antigos (e episódios que o plano novo não tem mais)
            # não podem ser reaproveitados. Apaga tudo logo no começo: se o app fechar no meio, continuar
            # (sem refazer) escreve só o que falta, sem misturar o plano velho com os roteiros novos.
            for arq in pasta_rot.glob("ep*.json"):
                arq.unlink()
            for velho in ("texto.txt", "topicos.json", "plano.json"):
                (self.pasta / velho).unlink(missing_ok=True)
            for n in range(1, 100):
                if (self.pasta / f"ep{n:02d}").exists() or any((self.pasta / "videos").glob(f"{n:02d} - *.mp4")):
                    invalidar_episodio(self.pasta, n)
        texto_arq = self.pasta / "texto.txt"
        if refazer or not texto_arq.exists():
            self.log(f"Lendo {self.material.name}...")
            texto_arq.parent.mkdir(parents=True, exist_ok=True)
            texto_arq.write_text(extrair_texto(self.material, self.cfg, self.log), encoding="utf-8")
        texto = texto_arq.read_text(encoding="utf-8")
        self.log(f"Material com {len(texto):,} caracteres")
        figs: list[dict] = []
        if self.cfg.imagens.ativado and self.cfg.imagens.get("do_material", True):
            if refazer or not (figuras.pasta_figuras(self.pasta) / "figuras.json").exists():
                figuras.extrair(self.material, self.pasta, self.log)
            figs = figuras.carregar(self.pasta)

        topicos_arq = self.pasta / "topicos.json"
        if refazer or not topicos_arq.exists():
            if len(texto) <= int(self.cfg.roteiro.get("resumo_minimo", 6000) or 0):
                # material curto: o plano lê o texto inteiro direto (uma chamada ao modelo a menos)
                self.log("Material curto: indo direto para o plano (sem a etapa de resumo).")
                paragrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
                salvar_json(topicos_arq, [{"titulo": self.material.stem, "pontos": paragrafos or [texto]}])
            else:
                self.log("Resumindo o material em tópicos...")
                salvar_json(topicos_arq, escritor.resumir(texto))
        topicos = ler_json(topicos_arq)

        if refazer or not plano_arq.exists():
            self.log("Planejando a série...")
            salvar_json(plano_arq, escritor.planejar(topicos, len(texto)))
        plano = ler_json(plano_arq)
        self.log(f"Série \"{plano['titulo_serie']}\": {len(plano['episodios'])} vídeo(s)")
        for i, ep in enumerate(plano["episodios"], 1):
            self.log(f"   {i:02d}. {ep['titulo']}")

        roteiros = []
        grupos = figuras.dividir_por_episodio(figs, plano) if figs else []
        for i in range(len(plano["episodios"])):
            arq = pasta_rot / f"ep{i + 1:02d}.json"
            if refazer or not arq.exists():
                self.log(f"Escrevendo roteiro {i + 1}/{len(plano['episodios'])}...")
                figs_ep = grupos[i] if grupos else []
                novo = escritor.escrever(plano, i, figs_ep)
                if figs_ep:
                    figuras.encaixar(novo.falas, figs_ep)
                salvar_json(arq, novo.para_dict())
                invalidar_episodio(self.pasta, i + 1)
            roteiros.append(Roteiro.de_dict(ler_json(arq)))
        escritor.liberar()
        return roteiros

    # ------------------------------------------------------------------
    def _com_quiz(self, r: Roteiro) -> bool:
        return bool(self.cfg.roteiro.get("quiz", True)) and bool(falas_do_quiz(r.quiz, r.idioma or None))

    def narrar(self, roteiros: list[Roteiro]) -> dict[int, float]:
        duracoes, pendentes = {}, []
        for r in roteiros:
            ep = self.pasta / f"ep{r.numero:02d}"
            tempos = ep / "roteiro_tempos.json"
            dados = ler_json(tempos) if tempos.exists() and (ep / "narracao.wav").exists() else None
            if dados and not self._refazer("narracao") and precisa_renarrar_roteiro(self.cfg, dados.get("voz"), r.dialogo):
                self.log(f"Vídeo {r.numero}: a voz mudou desde a última narração, narrando de novo.")
                dados = None
            if dados and not self._refazer("narracao"):
                tem_quiz = any(f.get("tipo") for f in (dados.get("roteiro") or {}).get("falas", []))
                if tem_quiz != self._com_quiz(r):  # o quiz foi ligado ou desligado
                    dados = None
            if dados and not self._refazer("narracao"):
                r.falas = Roteiro.de_dict(dados["roteiro"]).falas
                duracoes[r.numero] = dados["duracao"]
            else:
                pendentes.append(r)
        if pendentes:
            self.log(f"Carregando voz ({self.cfg.narracao.motor})...")
            if self.cfg.narracao.motor == "qwen":
                from .desempenho import garantir_vram, vram_voz
                garantir_vram(self.cfg, vram_voz(self.cfg), "a voz", self.log)
            motor = criar_motor(self.cfg, self.log)
            motor_b = None
            if any(r.dialogo for r in pendentes):
                self.log("Carregando a segunda voz do diálogo...")
                motor_b = criar_motor_b(self.cfg, motor, self.log)
            for r in pendentes:
                ep = self.pasta / f"ep{r.numero:02d}"
                self.log(f"Narrando vídeo {r.numero}...")
                (ep / "roteiro_tempos.json").unlink(missing_ok=True)  # fechar no meio não deixa narração velha valendo
                if self._com_quiz(r):
                    r.falas = [f for f in r.falas if not f.tipo] + falas_do_quiz(r.quiz, r.idioma or None)
                d = narrar_roteiro(motor, r, ep / "narracao.wav", float(self.cfg.narracao.pausa_entre_falas),
                                   motor_b if r.dialogo else None, float(self.cfg.narracao.get("pausa_quiz", 3.0)))
                salvar_json(ep / "roteiro_tempos.json",
                            {"duracao": d, "voz": assinatura_roteiro(motor, motor_b, r.dialogo),
                             "roteiro": r.para_dict()})
                # narração nova: legendas e vídeo desse episódio saem de novo
                (ep / "palavras.json").unlink(missing_ok=True)
                apagar_video(self.pasta, r.numero)
                duracoes[r.numero] = d
                self.log(f"   {d:.1f}s de narração")
            if motor_b is not None:
                motor_b.liberar()
            motor.liberar()
        return duracoes

    def refazer_falas(self, n: int, indices: list[int]) -> None:
        """Narra de novo só algumas falas do vídeo n (quando uma saiu estranha), com a mesma voz da
        narração guardada, e encaixa no lugar. Depois o rodar() refaz só as legendas e o vídeo dele."""
        ep = self.pasta / f"ep{n:02d}"
        tempos, wav = ep / "roteiro_tempos.json", ep / "narracao.wav"
        if not (tempos.exists() and wav.exists()):
            raise RuntimeError(f"O vídeo {n} ainda não foi narrado: gere o vídeo inteiro primeiro.")
        dados = ler_json(tempos)
        usar_assinatura(self.cfg, dados.get("voz"))  # a mesma voz, senão o rodar() narraria tudo de novo
        roteiro = Roteiro.de_dict(dados["roteiro"])
        indices = sorted({int(i) for i in indices if 0 <= int(i) < len(roteiro.falas)})
        if not indices:
            raise RuntimeError("Escolha pelo menos uma fala para refazer.")
        audio, taxa = sf.read(wav, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        self.log(f"Carregando voz ({self.cfg.narracao.motor})...")
        motor = criar_motor(self.cfg, self.log)
        motor_b = None
        try:
            if any(roteiro.falas[i].quem == "b" for i in indices):
                motor_b = criar_motor_b(self.cfg, motor, self.log)
            base, _, voz_b = (dados.get("voz") or "").partition("|b:")
            if (base and getattr(motor, "assinatura", None) not in (None, base)) or \
                    (motor_b is not None and voz_b and motor_b.assinatura != voz_b):
                raise RuntimeError("A voz com que esse vídeo foi narrado não está disponível agora. "
                                   "Use Trocar voz para narrar o vídeo inteiro com outra voz.")
            if motor.taxa != taxa:
                raise RuntimeError("A narração guardada tem outro formato de áudio. Use Trocar voz para narrar de novo.")
            v = float(getattr(motor, "velocidade_externa", 1.0) or 1.0)
            for i in reversed(indices):  # de trás para frente: as posições das anteriores não mudam
                f = roteiro.falas[i]
                self.log(f"Refazendo a fala {i + 1} do vídeo {n}: {f.texto[:60]}")
                novo = fala_com_motor(f, motor, motor_b)
                if abs(v - 1.0) > 0.01:
                    novo = acelerar(novo, taxa, v)
                a, b = int(round(f.inicio * taxa)), min(int(round(f.fim * taxa)), len(audio))
                pico = float(np.max(np.abs(audio[a:b]))) if b > a else 0.95
                novo = novo / (float(np.max(np.abs(novo))) or 1.0) * (pico or 0.95)  # mesmo volume de antes
                audio = np.concatenate([audio[:a], novo.astype(np.float32), audio[b:]])
                delta = (len(novo) - (b - a)) / taxa
                f.fim = f.inicio + len(novo) / taxa
                for g in roteiro.falas[i + 1:]:
                    g.inicio += delta
                    g.fim += delta
        finally:
            if motor_b is not None:
                motor_b.liberar()
            motor.liberar()
        sf.write(wav, audio, taxa)
        dados.update(duracao=len(audio) / taxa, roteiro=roteiro.para_dict())
        salvar_json(tempos, dados)
        (ep / "palavras.json").unlink(missing_ok=True)
        apagar_video(self.pasta, n)

    def legendar(self, roteiros: list[Roteiro], duracoes: dict[int, float]) -> None:
        alinhar = None
        for r in roteiros:
            ep = self.pasta / f"ep{r.numero:02d}"
            arq = ep / "palavras.json"
            if self._refazer("narracao") or not arq.exists():
                if alinhar is None:
                    self.log(f"Carregando alinhador de legendas ({self.cfg.legendas.alinhamento})...")
                    alinhar = criar_alinhador(self.cfg)
                self.log(f"Sincronizando legendas do vídeo {r.numero}...")
                salvar_json(arq, [asdict(p) for p in alinhar(ep / "narracao.wav", r)])
            palavras = [Palavra(**p) for p in ler_json(arq)]
            gerar_ass(palavras, r, self.cfg, ep / "legendas.ass", duracoes[r.numero])

    def renderizar(self, roteiros: list[Roteiro], duracoes: dict[int, float]) -> list[Path]:
        pasta_videos = self.pasta / "videos"
        pasta_videos.mkdir(parents=True, exist_ok=True)
        provedor = criar_provedor(self.cfg)
        saidas = []
        for r in roteiros:
            ep = self.pasta / f"ep{r.numero:02d}"
            destino = pasta_videos / f"{r.numero:02d} - {slug(r.titulo)}.mp4"
            if destino.exists() and not self._refazer("video"):
                self.log(f"Vídeo {r.numero} já existe: {destino.name}")
                saidas.append(destino)
                continue
            self.log(f"Montando vídeo {r.numero}/{r.total}: {r.titulo}")
            fundo = provedor.preparar(r, duracoes[r.numero], ep)
            montar(r, fundo, ep / "narracao.wav", ep / "legendas.ass", duracoes[r.numero], self.cfg, destino)
            saidas.append(destino)
        return saidas

    # ------------------------------------------------------------------
    def rodar(self, so_roteiro: bool = False) -> list[Path]:
        roteiros = self.roteiros()
        if self.so:
            roteiros = [r for r in roteiros if r.numero in self.so]
        if so_roteiro:
            self.log(f"Roteiros prontos em {self.pasta / 'roteiros'}. Edite à vontade e rode de novo.")
            return []
        duracoes = self.narrar(roteiros)
        self.legendar(roteiros, duracoes)
        saidas = self.renderizar(roteiros, duracoes)
        self.log(f"Pronto! {len(saidas)} vídeo(s) em {self.pasta / 'videos'}")
        # refazendo só alguns vídeos: os outros continuam no resumo
        arq_resumo = self.pasta / "resumo.json"
        try:
            resumo = {e["numero"]: e for e in json.loads(arq_resumo.read_text(encoding="utf-8"))} if self.so else {}
        except (OSError, ValueError, KeyError, TypeError):
            resumo = {}
        resumo.update({r.numero: {"numero": r.numero, "titulo": r.titulo, "duracao": round(duracoes[r.numero], 1)}
                       for r in roteiros})
        arq_resumo.write_text(json.dumps([resumo[k] for k in sorted(resumo)], ensure_ascii=False, indent=2),
                              encoding="utf-8")
        return saidas
