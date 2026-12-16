"""Testa a organização das pastas: migração do layout antigo, config do usuário e o botão Atualizar.
Não precisa de GPU nem de internet (o "GitHub" é um repositório git local).

  python recursos/app/tests/teste_organizacao.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent  # recursos/app
sys.path.insert(0, str(APP))

from doomresume import atualizacao, config, inicio  # noqa: E402


def escrever(p: Path, texto: str = "x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")
    return p


def teste_migracao(tmp: Path) -> None:
    raiz = tmp / "programa"
    rec = raiz / "recursos"
    # Como a pasta fica no PC depois do git pull da versão nova:
    # o código antigo sumiu (sobrou o cache do Python) e os arquivos do usuário continuam onde estavam.
    escrever(raiz / "modelos" / "huggingface" / "hub" / "modelo.bin", "pesado")
    escrever(raiz / "vozes" / "gamer" / "referencia.wav", "voz")
    escrever(raiz / "vozes" / "minhas.yaml", "vozes: []")
    escrever(raiz / "vozes" / "LEIA.txt", "antigo")  # git já trouxe o novo em recursos/vozes
    escrever(raiz / "perfis" / "meu_chato.yaml", "nome: Meu chato")
    escrever(raiz / "assets" / "gameplay" / "minecraft.mp4", "video")
    escrever(raiz / "assets" / "musica" / "lofi.mp3", "musica")
    escrever(raiz / "assets" / "imagens" / "chocado.png", "img")
    escrever(raiz / "interface.json", "{}")
    escrever(raiz / "lab5.pdf", "pdf")
    escrever(raiz / "doomresume" / "__pycache__" / "config.cpython-312.pyc", "pyc")
    escrever(raiz / "doomresume" / "gui" / "__pycache__" / "servidor.cpython-312.pyc", "pyc")
    escrever(raiz / "tests" / "__pycache__" / "t.cpython-312.pyc", "pyc")
    escrever(raiz / "saida" / "lab5" / "videos" / "01.mp4", "video pronto")
    # O que o git trouxe:
    escrever(rec / "vozes" / "LEIA.txt", "novo")
    escrever(rec / "vozes" / "catalogo.yaml", "vozes: []")
    escrever(rec / "gameplay" / "LEIA.txt", "novo")
    # Um conflito: o usuário já tem um arquivo com o mesmo nome no destino
    escrever(raiz / "assets" / "imagens" / "duplicada.png", "antiga")
    escrever(rec / "imagens" / "duplicada.png", "nova")

    avisos: list[str] = []
    feitos = inicio.migrar(avisos.append, raiz, rec)

    assert (rec / "modelos" / "huggingface" / "hub" / "modelo.bin").read_text() == "pesado"
    assert (rec / "vozes" / "gamer" / "referencia.wav").exists()
    assert (rec / "vozes" / "minhas.yaml").exists()
    assert (rec / "vozes" / "LEIA.txt").read_text() == "novo", "não pode sobrescrever o arquivo do git"
    assert (rec / "personalidades" / "meu_chato.yaml").exists()
    assert (rec / "gameplay" / "minecraft.mp4").exists() and (rec / "gameplay" / "LEIA.txt").exists()
    assert (rec / "musica" / "lofi.mp3").exists()
    assert (rec / "imagens" / "chocado.png").exists()
    assert (rec / "interface.json").exists()
    assert (rec / "materiais" / "lab5.pdf").exists()
    assert (raiz / "saida" / "lab5" / "videos" / "01.mp4").exists(), "saida/ fica onde está"
    # o conflito fica no lugar antigo, sem perder nada, e é avisado
    assert (raiz / "assets" / "imagens" / "duplicada.png").read_text() == "antiga"
    assert (rec / "imagens" / "duplicada.png").read_text() == "nova"
    assert any("duplicada.png" in a for a in avisos), avisos
    # sobras de código antigo (só cache) somem; pastas antigas vazias também
    for nome in ("doomresume", "tests", "modelos", "vozes", "perfis"):
        assert not (raiz / nome).exists(), nome
    assert sorted(p.name for p in raiz.iterdir()) == ["assets", "recursos", "saida"], list(raiz.iterdir())
    assert len(feitos) >= 9, feitos

    # rodar de novo não faz nada
    assert inicio.migrar(lambda *_: None, raiz, rec) == []

    # uma pasta antiga com arquivo de verdade dentro nunca é apagada
    escrever(raiz / "prompts" / "meu_estilo.md", "meu")
    escrever(raiz / "prompts" / "__pycache__" / "x.pyc", "pyc")
    inicio.migrar(lambda *_: None, raiz, rec)
    assert (raiz / "prompts" / "meu_estilo.md").exists()

    # arquivo em uso no Windows (rename falha): não copia nem perde nada, só tenta de novo depois
    escrever(raiz / "modelos" / "em_uso.bin", "grande")
    rename_original = Path.rename

    def rename_falha(self, alvo):
        raise PermissionError(13, "Permission denied")

    Path.rename = rename_falha
    try:
        avisos.clear()
        assert inicio.migrar(avisos.append, raiz, rec) == []
    finally:
        Path.rename = rename_original
    assert (raiz / "modelos" / "em_uso.bin").exists() and not (rec / "modelos" / "em_uso.bin").exists()
    assert any("tento de novo" in a for a in avisos), avisos
    inicio.migrar(lambda *_: None, raiz, rec)
    assert (rec / "modelos" / "em_uso.bin").exists() and not (raiz / "modelos").exists()
    print("OK migração das pastas antigas")


def teste_config(tmp: Path) -> None:
    tmp.mkdir(parents=True, exist_ok=True)
    original = config.CONFIG
    try:
        config.CONFIG = tmp / "config.yaml"
        cfg = config.carregar()
        assert config.CONFIG.exists(), "o config.yaml do usuário é criado na primeira vez"
        assert cfg.roteiro.modelo and cfg.saida == "saida"
        config.CONFIG.write_text("roteiro:\n  modelo: qwen3:8b\nlegendas:\n  tamanho: 120\n", encoding="utf-8")
        cfg = config.carregar()
        assert cfg.roteiro.modelo == "qwen3:8b" and cfg.legendas.tamanho == 120
        assert cfg.roteiro.estilo == "brainrot", "o resto continua vindo do padrão"
        extra = escrever(tmp / "extra.yaml", "roteiro:\n  estilo: fofoca\n")
        cfg = config.carregar(extra, {"legendas": {"tamanho": 99}})
        assert (cfg.roteiro.modelo, cfg.roteiro.estilo, cfg.legendas.tamanho) == ("qwen3:8b", "fofoca", 99)
        assert config.caminho("saida") == config.RAIZ / "saida"
        assert config.caminho(cfg.fundo.pasta) == config.RECURSOS / "gameplay"
        assert (config.APP / "fontes" / "Anton-Regular.ttf").exists()
        assert (config.APP / "prompts" / "sistema.md").exists()
        assert (config.RAIZ / "DoomResume.exe").exists()
    finally:
        config.CONFIG = original
    print("OK config padrão + config do usuário")


def git(pasta: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=pasta, check=True, capture_output=True, text=True).stdout


def publicar(dev: Path, arquivo: str, conteudo: str, mensagem: str, versao: str = "", notas: str = "") -> None:
    """Um commit no main do "GitHub"; com versao, também publica a release (tag vX.Y.Z)."""
    escrever(dev / "recursos" / "app" / arquivo, conteudo)
    git(dev, "add", ".")
    git(dev, "commit", "-q", "-m", mensagem)
    git(dev, "push", "-q", "origin", "HEAD:main")
    if versao:
        if notas:
            git(dev, "tag", "-a", f"v{versao}", "-m", f"DoomResume {versao}\n\n{notas}")
        else:
            git(dev, "tag", f"v{versao}")
        git(dev, "push", "-q", "origin", f"v{versao}")


def teste_atualizacao(tmp: Path) -> None:
    os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    tmp.mkdir(parents=True, exist_ok=True)
    github = tmp / "github.git"
    git(tmp, "init", "-q", "--bare", "-b", "main", str(github))
    dev = tmp / "dev"
    git(tmp, "clone", "-q", str(github), str(dev))
    escrever(dev / "recursos" / "app" / "requirements.txt", "pyyaml\n")
    publicar(dev, "gerar.py", "v1", "v1", versao="0.2.0")

    pc = tmp / "pc"
    git(tmp, "clone", "-q", str(github), str(pc))
    escrever(pc / "recursos" / "gameplay" / "meu.mp4", "seu arquivo")  # fora do git: não pode ser tocado
    gerar = pc / "recursos" / "app" / "gerar.py"

    pasta_original, versao_original = atualizacao.PASTA, atualizacao.__version__
    instalou: list[list[str]] = []
    try:
        atualizacao.PASTA = pc
        atualizacao.__version__ = "0.2.0"
        v = atualizacao.verificar()
        assert v["pode"] and not v["nova"] and v["versao"] == "0.2.0", v

        # trabalho em andamento no main, sem release: não oferece atualização
        publicar(dev, "gerar.py", "v2-meio", "Vozes pela metade")
        v = atualizacao.verificar()
        assert v["pode"] and not v["nova"], v
        r = atualizacao.atualizar(lambda *_: None)
        assert r["ok"] and not r["reiniciar"] and gerar.read_text() == "v1", r

        # release publicada com notas: oferece, mostra as notas, e verificar não muda nada
        publicar(dev, "gerar.py", "v2", "Termina as vozes", versao="0.3.0",
                 notas="- Pacote de vozes novo\n- Botão de procurar atualizações")
        v = atualizacao.verificar()
        assert v["nova"] and v["ultima"] == "0.3.0", v
        assert v["novidades"] == ["Pacote de vozes novo", "Botão de procurar atualizações"], v
        assert gerar.read_text() == "v1", "verificar não muda nada"

        # atualizar vai até a release (sem pip, a lista de bibliotecas não mudou)
        r = atualizacao.atualizar(lambda *_: None)
        assert r["ok"] and r["reiniciar"] and not r["bibliotecas"] and r["versao"] == "0.3.0", r
        assert gerar.read_text() == "v2"
        assert (pc / "recursos" / "gameplay" / "meu.mp4").read_text() == "seu arquivo"
        atualizacao.__version__ = "0.3.0"
        assert not atualizacao.verificar()["nova"]

        # a 0.10.0 é mais nova que a 0.9.0 (comparação por número, não por texto)
        publicar(dev, "gerar.py", "v9", "v9", versao="0.9.0")
        publicar(dev, "gerar.py", "v10", "Release sem notas", versao="0.10.0")
        v = atualizacao.verificar()
        assert v["ultima"] == "0.10.0" and "Release sem notas" in v["novidades"], v

        # requirements.txt mudou: o pip NÃO roda com o programa aberto (no Windows ele não troca
        # arquivos em uso). Fica pendente, e o "Reabrir agora" abre a janela que instala.
        escrever(dev / "recursos" / "app" / "requirements.txt", "pyyaml\nnumpy\n")
        publicar(dev, "gerar.py", "v11", "Nova biblioteca", versao="0.11.0")
        from doomresume import instalacao
        original = (instalacao.PENDENTE, instalacao.instalar_requisitos, instalacao.abrir_janela_de_instalacao)
        instalacao.PENDENTE = tmp / "instalar_bibliotecas.pendente"
        instalacao.instalar_requisitos = lambda *_a, **_k: instalou.append(["pip"]) or True
        instalacao.abrir_janela_de_instalacao = lambda **kw: instalou.append(["janela", kw["motivo"]])
        try:
            r = atualizacao.atualizar(lambda *_: None)
            assert r["ok"] and r["bibliotecas"] and r["instalar"] and r["versao"] == "0.11.0", r
            assert instalacao.pendente() and instalou == [], instalou
            atualizacao.reiniciar()
            assert instalou == [["janela", "atualizacao"]], instalou
        finally:
            instalacao.PENDENTE, instalacao.instalar_requisitos, instalacao.abrir_janela_de_instalacao = original
        assert gerar.read_text() == "v11"

        # mudança local num arquivo do programa: não atualiza à força, explica
        publicar(dev, "gerar.py", "v12", "v12", versao="0.12.0")
        escrever(gerar, "mexi aqui")
        r = atualizacao.atualizar(lambda *_: None)
        assert not r["ok"] and "erro" in r, r
        assert gerar.read_text() == "mexi aqui"

        # sem conexão com o GitHub
        git(pc, "remote", "set-url", "origin", str(tmp / "nao_existe.git"))
        v = atualizacao.verificar()
        assert not v["pode"] and "conexão" in v["motivo"], v

        # pasta que não é um clone git
        atualizacao.PASTA = tmp / "sem_git"
        (tmp / "sem_git").mkdir()
        v = atualizacao.verificar()
        assert not v["pode"] and v["motivo"], v
    finally:
        atualizacao.PASTA, atualizacao.__version__ = pasta_original, versao_original
    print("OK atualização (só releases, notas, pip só quando precisa, não força)")


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    try:
        teste_migracao(tmp / "m")
        teste_config(tmp / "c")
        teste_atualizacao(tmp / "a")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK organização")


if __name__ == "__main__":
    main()
