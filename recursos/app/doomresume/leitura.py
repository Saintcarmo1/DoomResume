"""Extrai texto do material de estudo: PDF, TXT, MD, DOCX, PPTX, fotos de caderno (lidas por um
modelo de visão do Ollama) e páginas da web (salvas como .md na hora do envio)."""
from __future__ import annotations

import re
from pathlib import Path


EXT_IMAGEM = {".jpg", ".jpeg", ".png", ".webp"}
FOTOS = ".fotos"  # o "material" de fotos: um arquivo com a lista das fotos (que ficam em fotos/)


def extrair_texto(arquivo: str | Path, cfg=None, log=print) -> str:
    arquivo = Path(arquivo)
    ext = arquivo.suffix.lower()
    if ext == ".pdf":
        texto = _pdf(arquivo)
    elif ext in {".txt", ".md"}:
        texto = arquivo.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".docx":
        texto = _docx(arquivo)
    elif ext == ".pptx":
        texto = _pptx(arquivo)
    elif ext == FOTOS:
        texto = _fotos(arquivo, cfg, log)
    else:
        raise ValueError(f"Formato não suportado: {ext} (use PDF, DOCX, PPTX, TXT, MD, fotos ou um link)")
    texto = limpar(texto)
    if len(texto) < 200:
        raise ValueError("Quase nenhum texto encontrado. Se o PDF for escaneado (imagem), "
                         "mande as páginas como fotos (o DoomResume lê as fotos) ou passe por um OCR.")
    return texto


def _pptx(arquivo: Path) -> str:
    """Texto de cada slide, na ordem, mais as anotações do apresentador."""
    import zipfile

    def numero(nome: str) -> int:
        m = re.search(r"(\d+)\.xml$", nome)
        return int(m.group(1)) if m else 0

    import html
    saida = []
    with zipfile.ZipFile(arquivo) as z:
        nomes = z.namelist()
        slides = sorted((n for n in nomes if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=numero)
        for n in slides:
            texto = html.unescape(_texto_pptx(z.read(n).decode("utf-8", errors="ignore")))
            notas = f"ppt/notesSlides/notesSlide{numero(n)}.xml"
            if notas in nomes:
                extra = html.unescape(_texto_pptx(z.read(notas).decode("utf-8", errors="ignore")))
                if extra:
                    texto += f"\n{extra}"
            if texto.strip():
                saida.append(f"Slide {numero(n)}\n{texto.strip()}")
    return "\n\n".join(saida)


def _texto_pptx(xml: str) -> str:
    linhas = []
    for par in re.findall(r"<a:p>.*?</a:p>|<a:p .*?</a:p>", xml, flags=re.S):
        t = "".join(re.findall(r"<a:t>([^<]*)</a:t>", par)).strip()
        if t and not re.fullmatch(r"\d{1,3}", t):  # número do slide solto
            linhas.append(t)
    return "\n".join(linhas)


def _fotos(arquivo: Path, cfg=None, log=print) -> str:
    """Lê fotos de caderno, lousa ou livro com um modelo de visão do Ollama (roteiro.modelo_visao).
    O texto de cada foto fica guardado ao lado dela (.txt) para não ler de novo."""
    import base64

    import requests

    if cfg is None:
        from .config import carregar
        cfg = carregar()
    r = cfg["roteiro"]
    url, modelo = str(r.get("url") or "http://localhost:11434").rstrip("/"), r.get("modelo_visao") or r.get("modelo") or "gemma4:12b"
    pasta = arquivo.parent / "fotos"
    nomes = [n.strip() for n in arquivo.read_text(encoding="utf-8").splitlines() if n.strip()]
    textos = []
    for i, nome in enumerate(nomes, 1):
        foto = pasta / Path(nome).name
        if not foto.exists():
            continue
        lido = foto.with_suffix(foto.suffix + ".txt")
        if lido.exists():
            textos.append(lido.read_text(encoding="utf-8"))
            continue
        log(f"  lendo a foto {i}/{len(nomes)} ({foto.name}) com {modelo}...")
        corpo = {"model": modelo, "stream": False, "think": False, "options": {"temperature": 0.1},
                 "messages": [{"role": "user", "images": [base64.b64encode(foto.read_bytes()).decode()],
                               "content": "Transcreva TODO o texto desta foto de material de estudo (caderno, "
                                          "lousa, livro ou slide), no idioma em que está escrito, na ordem de leitura. Inclua "
                                          "fórmulas, setas e esquemas descritos em palavras. Não resuma, não "
                                          "comente e não invente: se uma parte estiver ilegível, escreva [ilegível]."}]}
        try:
            resp = requests.post(f"{url}/api/chat", json=corpo, timeout=600)
            if resp.status_code == 400 and "think" in resp.text.lower():
                corpo.pop("think", None)  # modelo sem modo "pensar"
                resp = requests.post(f"{url}/api/chat", json=corpo, timeout=600)
            if resp.status_code == 404:
                raise ValueError(f"O modelo de visão '{modelo}' não está baixado. Rode: ollama pull {modelo}")
            resp.raise_for_status()
            texto = resp.json()["message"]["content"].strip()
        except requests.RequestException as e:
            raise ValueError(f"Não consegui ler as fotos: o Ollama não respondeu ({e}).") from e
        lido.write_text(texto, encoding="utf-8")
        textos.append(texto)
    try:  # tira o modelo de visão da placa de vídeo antes do modelo do roteiro
        requests.post(f"{url}/api/generate", json={"model": modelo, "keep_alive": 0}, timeout=30)
    except requests.RequestException:
        pass
    return "\n\n".join(textos)


def pagina_web(url: str, timeout: int = 30) -> tuple[str, str]:
    """Baixa uma página e devolve (título, texto em markdown simples). Só o conteúdo: sem menus,
    rodapés, scripts e propagandas."""
    from html.parser import HTMLParser

    import requests

    if not re.match(r"^https?://", url.strip(), flags=re.I):
        url = "https://" + url.strip()
    r = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0 (DoomResume)"})
    r.raise_for_status()
    if "html" not in r.headers.get("content-type", "html"):
        raise ValueError("Esse link não é uma página (é um arquivo). Baixe o arquivo e envie ele.")
    r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding

    class Leitor(HTMLParser):
        PULAR = {"script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg", "button", "iframe"}
        BLOCOS = {"p", "h1", "h2", "h3", "h4", "li", "td", "th", "blockquote", "pre", "dd", "dt", "figcaption"}

        CAIXAS = PULAR | {"div", "section", "ul", "ol", "article", "main", "table"}

        def __init__(self):
            super().__init__()
            self.pilha: list[tuple[str, bool]] = []  # caixas abertas e se cada uma está sendo pulada
            self.atual, self.blocos, self.titulo, self.no_titulo, self.tag = [], [], "", False, ""

        @property
        def pular(self) -> bool:
            return any(p for _, p in self.pilha)

        def handle_starttag(self, tag, attrs):
            if tag in self.CAIXAS:
                classes = " ".join(v or "" for k, v in attrs if k in ("class", "id")).lower()
                lixo = tag in self.PULAR or bool(re.search(
                    r"\b(menu|cookie|banner|sidebar|comment|share|footer|navbar|advert|anuncio|newsletter)", classes))
                self.pilha.append((tag, lixo))
            if tag == "title":
                self.no_titulo = True
            if tag in self.BLOCOS:
                self._fechar()
                self.tag = tag

        def handle_endtag(self, tag):
            if tag in self.CAIXAS and any(t == tag for t, _ in self.pilha):
                while self.pilha:
                    t, _ = self.pilha.pop()
                    if t == tag:
                        break
            if tag == "title":
                self.no_titulo = False
            if tag in self.BLOCOS:
                self._fechar()

        def handle_data(self, data):
            if self.no_titulo:
                self.titulo += data
            elif not self.pular and self.tag:
                self.atual.append(data)

        def _fechar(self):
            t = re.sub(r"\s+", " ", "".join(self.atual)).strip()
            if t and (len(t) > 25 or self.tag.startswith("h")):
                self.blocos.append(("#" * int(self.tag[1]) + " " + t) if re.fullmatch(r"h\d", self.tag) else
                                   (f"- {t}" if self.tag == "li" else t))
            self.atual, self.tag = [], ""

    leitor = Leitor()
    leitor.feed(r.text)
    leitor._fechar()
    titulo = re.sub(r"\s+", " ", leitor.titulo).strip() or url
    return titulo, "\n\n".join(leitor.blocos)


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
