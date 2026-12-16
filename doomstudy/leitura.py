"""Extrai texto do material de estudo (PDF, TXT, MD, DOCX)."""
from __future__ import annotations

import re
from pathlib import Path


def extrair_texto(arquivo: str | Path) -> str:
    arquivo = Path(arquivo)
    ext = arquivo.suffix.lower()
    if ext == ".pdf":
        texto = _pdf(arquivo)
    elif ext in {".txt", ".md"}:
        texto = arquivo.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".docx":
        texto = _docx(arquivo)
    else:
        raise ValueError(f"Formato não suportado: {ext} (use PDF, TXT, MD ou DOCX)")
    texto = limpar(texto)
    if len(texto) < 200:
        raise ValueError("Quase nenhum texto encontrado. Se o PDF for escaneado (imagem), "
                         "passe ele por um OCR antes (ex.: ocrmypdf).")
    return texto


def _pdf(arquivo: Path) -> str:
    import pymupdf as fitz

    paginas = []
    with fitz.open(arquivo) as doc:
        for pagina in doc:
            paginas.append(pagina.get_text("text", sort=True))
    return "\n\n".join(paginas)


def _docx(arquivo: Path) -> str:
    import zipfile

    with zipfile.ZipFile(arquivo) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)


def limpar(texto: str) -> str:
    texto = texto.replace("\r", "")
    texto = re.sub(r"-\n(\w)", r"\1", texto)            # junta palavras hifenizadas na quebra
    texto = re.sub(r"(?m)^\s*\d{1,4}\s*$", "", texto)   # números de página soltos
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def dividir_em_blocos(texto: str, tamanho: int) -> list[str]:
    """Divide em blocos de ~tamanho caracteres sem cortar parágrafos no meio."""
    paragrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    blocos, atual = [], ""
    for p in paragrafos:
        if len(atual) + len(p) > tamanho and atual:
            blocos.append(atual)
            atual = ""
        while len(p) > tamanho:  # parágrafo gigante
            blocos.append(p[:tamanho])
            p = p[tamanho:]
        atual = f"{atual}\n\n{p}" if atual else p
    if atual:
        blocos.append(atual)
    return blocos
