"""Versão 0.9: idioma e sotaque, erros claros, retomar trabalho interrompido, limpar Recentes,
gravações que não ficam pela metade e o conserto de permissões.

    python recursos/app/tests/teste_09.py
"""
from __future__ import annotations

import errno
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import HTTPServer
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "tests"))

import teste_ponta_a_ponta as base  # noqa: E402
from doomresume import erros, idiomas, vozes  # noqa: E402
from doomresume.config import Secao, carregar  # noqa: E402
from doomresume.modelos import falas_do_quiz  # noqa: E402
from doomresume.pipeline import Pipeline  # noqa: E402
from doomresume.roteirista import ler_json, salvar_json  # noqa: E402

TMP = base.RAIZ / "saida" / "_teste_09"


def teste_idiomas() -> None:
    # vozes: cada voz do catálogo ganha a versão do idioma, com texto e sotaque de lá
    en = vozes.catalogo("en-US")
    assert en and all(v.nome.endswith("_en_us") and v.idioma == "en-US" for v in en)
    assert "gonna" in en[0].texto_referencia
    br = vozes.catalogo("pt-BR")
    assert br and not any(v.nome.endswith("_en_us") for v in br)
    assert idiomas.voz_no_idioma("narrador_animado_en_us", "es-419") == "narrador_animado_es_419"
    assert idiomas.voz_no_idioma("narrador_animado_en_us", "pt-BR") == "narrador_animado"
    # config: as vozes (e as reservas do Kokoro) trocam pelas do idioma
    cfg = carregar(sobrescrever={"idioma": "en-US", "narracao": {"motor": "qwen", "voz": "narrador_animado",
                                                                 "voz_dialogo": "narradora_animada"}})
    idiomas.aplicar_no_config(cfg)
    n = cfg.narracao
    assert n.voz == "narrador_animado_en_us" and n.voz_dialogo == "narradora_animada_en_us"
    assert n.kokoro_lang == "a" and n.voz_reserva == "am_adam" and n.voz_reserva_dialogo == "af_heart"
    cfg2 = carregar(sobrescrever={"idioma": "xx-YY"})
    assert idiomas.codigo(cfg2) == "pt-BR"  # idioma desconhecido cai no padrão
    # quiz narrado no idioma
    q = {"pergunta": "How many cells?", "opcoes": ["One", "Two", "Four"], "correta": 1}
    p, r = falas_do_quiz(q, "en-US")
    assert p.texto == "Quick quiz! How many cells? A: One. B: Two. C: Four." and r.texto == "Answer: B, Two!"
    assert falas_do_quiz(q)[0].texto.startswith("Quiz rápido!")
    # o projetista põe o sotaque do idioma (e não o brasileiro) na descrição da voz
    from doomresume.tts import qwen_tts
    pedidas = []
    p = qwen_tts.ProjetistaQwen.__new__(qwen_tts.ProjetistaQwen)
    p.modelo = mock.Mock(generate_voice_design=lambda **k: (pedidas.append(k), ([[0.0] * 10], 24000))[1])
    p.projetar("hi", "Young man.", "en-GB")
    assert pedidas[0]["language"] == "English" and "London" in pedidas[0]["instruct"]
    assert "Brazil" not in pedidas[0]["instruct"]
    print("OK idioma e sotaque: vozes, config, quiz e criação de vozes")


def teste_roteiro_no_idioma() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    base.preparar_assets(TMP / "assets")
    pdf = TMP / "fotossintese.pdf"
    base.criar_pdf(pdf)
    srv = HTTPServer(("127.0.0.1", 0), base.OllamaFalso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def cfg(idioma):
        return carregar(sobrescrever={
            "saida": str(TMP / "saida"), "idioma": idioma,
            "roteiro": {"url": f"http://127.0.0.1:{srv.server_port}", "caracteres_por_video": 200},
            "narracao": {"motor": "espeak"}, "legendas": {"alinhamento": "proporcional"},
            "fundo": {"pasta": str(TMP / "assets" / "gameplay")},
            "imagens": {"pasta": str(TMP / "assets" / "imagens")},
            "musica": {"pasta": str(TMP / "assets" / "musica")}, "video": {"encoder": "libx264"},
        })
    try:
        base.OllamaFalso.recebidos.clear()
        Pipeline(cfg("pt-BR"), pdf).roteiros()
        pasta = TMP / "saida" / "fotossintese"
        assert not ler_json(pasta / "roteiros" / "ep01.json").get("idioma")
        assert not any("IDIOMA DO VÍDEO" in str((c.get("messages") or [{}])[0].get("content", "")) for c in base.OllamaFalso.recebidos)
        # trocou para espanhol: os roteiros são escritos de novo, com a instrução do idioma
        base.OllamaFalso.recebidos.clear()
        Pipeline(cfg("es-419"), pdf).roteiros()
        assert ler_json(pasta / "roteiros" / "ep01.json")["idioma"] == "es-419"
        assert any("espanhol latino-americano" in str((c.get("messages") or [{}])[0].get("content", "")) for c in base.OllamaFalso.recebidos)
        # mesmo idioma: não escreve de novo
        base.OllamaFalso.recebidos.clear()
        Pipeline(cfg("es-419"), pdf).roteiros()
        assert not [c for c in base.OllamaFalso.recebidos if c.get("messages")]
    finally:
        srv.shutdown()
    print("OK roteiro no idioma escolhido (e reescrito quando o idioma muda)")


def teste_erros() -> None:
    e = PermissionError(errno.EACCES, "Permission denied", r"F:\Programas\DoomResume\recursos\vozes\x")
    assert "Consertar permissões" in erros.explicar(e)
    assert "sem memória" in erros.explicar(RuntimeError("CUDA out of memory. Tried to allocate"))
    assert "Ollama" in erros.explicar(ConnectionError("HTTPConnectionPool(host='localhost', port=11434)"))
    assert "ollama pull qwen3:14b" in erros.explicar(Exception('model "qwen3:14b" not found, try pulling it first'))
    assert "FFmpeg" in erros.explicar(subprocess.CalledProcessError(1, ["ffmpeg", "-i", "x"]))
    assert "Vozes" in erros.explicar(ModuleNotFoundError("No module named 'qwen_tts'", name="qwen_tts"))
    assert "disco está cheio" in erros.explicar(OSError(errno.ENOSPC, "No space left on device"))
    assert erros.explicar(ValueError("x" * 1000)).endswith("…")
    # pastas sem permissão: o teste cria e apaga um arquivo de verdade
    ok = TMP / "gravavel"
    assert erros.pastas_sem_permissao([ok]) == []
    with mock.patch.object(erros, "pasta_gravavel", lambda p: p.name != "ruim"):
        (ok / "ruim").mkdir(parents=True, exist_ok=True)
        assert erros.pastas_sem_permissao([ok]) == [ok / "ruim"]
    print("OK mensagens de erro claras e verificação de permissões")


def teste_gravacao_inteira() -> None:
    arq = TMP / "x.json"
    salvar_json(arq, {"a": 1})
    with mock.patch("pathlib.Path.write_text", side_effect=OSError("caiu")), mock.patch("os.replace") as rep:
        try:
            salvar_json(arq, {"a": 2})
        except OSError:
            pass
        rep.assert_not_called()
    assert ler_json(arq) == {"a": 1}  # o antigo continua inteiro
    # vídeo: monta num .parcial e só renomeia no fim (o pipeline de ponta a ponta usa esse caminho)
    import inspect

    from doomresume import montagem
    fonte = inspect.getsource(montagem.montar)
    assert '".parcial"' in fonte and "os.replace(parcial, destino)" in fonte
    print("OK arquivos nunca ficam pela metade")


def teste_servidor() -> None:
    import yaml
    c = TMP / "c.yaml"
    c.write_text(yaml.safe_dump({"saida": str(TMP / "srv"), "narracao": {"motor": "espeak"}}), encoding="utf-8")
    os.environ["DOOMRESUME_CONFIG"] = str(c)
    from fastapi.testclient import TestClient

    from doomresume.gui import servidor
    (TMP / "srv" / "Mitose").mkdir(parents=True, exist_ok=True)
    (TMP / "srv" / "Mitose" / "Mitose.md").write_text("# Mitose\nA mitose divide a célula.", encoding="utf-8")
    (TMP / "srv" / "Leis").mkdir(parents=True, exist_ok=True)
    (TMP / "srv" / "Leis" / "Leis.md").write_text("# Leis\nInércia.", encoding="utf-8")

    # um trabalho rodando e um na fila quando o app "fecha"
    rodando = threading.Event()

    def rodar_lento(self, so_roteiro=False):
        rodando.set()
        for _ in range(400):
            self.trabalho.registrar("...")
            time.sleep(0.02)
    with mock.patch.object(servidor.PipelineDaTela, "rodar", rodar_lento):
        cli = TestClient(servidor.criar_app())
        assert cli.post("/api/gerar", json={"projeto": "Mitose", "refazer": "roteiro", "fila": True}).status_code == 200
        assert cli.post("/api/gerar", json={"projeto": "Leis", "fila": True}).status_code == 200
        rodando.wait(5)
        salvo = json.loads((TMP / "srv" / ".trabalhos.json").read_text(encoding="utf-8"))
        assert salvo["atual"]["projeto"] == "Mitose" and [f["projeto"] for f in salvo["fila"]] == ["Leis"]
        assert cli.get("/api/projetos").status_code == 200 and all(p["nome"] != ".trabalhos.json" for p in cli.get("/api/projetos").json())

    # "reabre": aparece como interrompido; continuar pede de novo na ordem, sem refazer o que já tinha começado
    pedidos = []
    with mock.patch.object(servidor.PipelineDaTela, "rodar", lambda self, so_roteiro=False: pedidos.append((self.pasta.name, self.refazer))):
        cli = TestClient(servidor.criar_app())
        t = cli.get("/api/trabalho").json()
        assert [(i["projeto"], i["comecou"]) for i in t["interrompidos"]] == [("Mitose", True), ("Leis", False)], t
        r = cli.post("/api/interrompidos/continuar").json()
        assert r["retomados"] == 2 and not r["erros"] and not r["interrompidos"]
        for _ in range(100):
            if len(pedidos) == 2:
                break
            time.sleep(0.05)
        assert pedidos == [("Mitose", ""), ("Leis", "")], pedidos
        time.sleep(0.2)
        assert not (TMP / "srv" / ".trabalhos.json").exists()
        # descartar
        (TMP / "srv" / ".trabalhos.json").write_text(json.dumps({"atual": {"rota": "gerar", "projeto": "Leis", "tipo": "videos",
                                                                           "dados": {"projeto": "Leis"}}}), encoding="utf-8")
        cli = TestClient(servidor.criar_app())
        assert len(cli.get("/api/trabalho").json()["interrompidos"]) == 1
        assert cli.post("/api/interrompidos/descartar").json()["interrompidos"] == []
        assert not (TMP / "srv" / ".trabalhos.json").exists()

    # Recentes: tirar da lista sem apagar, e volta quando manda o material de novo
    assert cli.post("/api/projetos/Leis/ocultar", json={}).status_code == 200
    lista = {p["nome"]: p for p in cli.get("/api/projetos").json()}
    assert lista["Leis"]["oculto"] and (TMP / "srv" / "Leis" / "Leis.md").exists() and not lista["Mitose"]["oculto"]
    cli.post("/api/material", content=b"# Leis\nInercia.", headers={"X-Nome": "Leis.md"})
    assert not {p["nome"]: p for p in cli.get("/api/projetos").json()}["Leis"]["oculto"]

    # idioma nas opções e no sistema
    s = cli.get("/api/sistema").json()
    assert any(i["id"] == "en-US" for i in s["idiomas"]) and s["padrao"]["idioma"] == "pt-BR"
    cfg = servidor.montar_config(servidor.Opcoes(idioma="es-ES"))
    assert idiomas.codigo(cfg) == "es-ES"
    assert cli.get("/api/vozes?idioma=en-US").json()["idioma"] == "en-US"

    # erro inesperado vira mensagem clara
    with mock.patch.object(servidor, "info_projeto", side_effect=PermissionError(errno.EACCES, "Permission denied", "F:/x")):
        r = TestClient(cli.app, raise_server_exceptions=False).get("/api/projetos")
    assert r.status_code == 500 and "Consertar permissões" in r.json()["detail"], (r.status_code, r.text[:300])
    # Verificar o PC aponta as pastas sem permissão
    with mock.patch.object(erros, "pastas_sem_permissao", lambda ps: [Path("F:/x")]):
        itens = {i["id"]: i for i in cli.get("/api/verificacao").json()["itens"]}
    assert itens["permissoes"]["estado"] == "erro" and itens["permissoes"]["acao"] == "permissoes"
    print("OK servidor: retomar interrompidos, limpar Recentes, idioma e erros claros")


if __name__ == "__main__":
    try:
        TMP.mkdir(parents=True, exist_ok=True)
        teste_idiomas()
        teste_erros()
        teste_gravacao_inteira()
        teste_roteiro_no_idioma()
        teste_servidor()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
