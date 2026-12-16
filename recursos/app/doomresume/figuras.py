"""Figuras do próprio material (imagens do PDF, do PowerPoint e do Word) para pipocar no vídeo.

Na leitura do material as figuras vão para saida/<material>/figuras/ (fig1.png, fig2.jpg, ...) com
um figuras.json que guarda a página e o texto em volta de cada uma. O roteirista recebe essa lista e
pode pôr "fig2" no campo 'imagem' de uma fala; as que ele não usar são distribuídas pelas falas que
falam do mesmo assunto (ou espalhadas), para o vídeo sempre mostrar o que está no material.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path

from .alinhamento import normalizar

PASTA = "figuras"
MIN_LADO = 160          # ícones, marcadores e logotipos pequenos ficam de fora
MAX_FIGURAS = 30
PREFIXO = "fig"
_CHAVE = re.compile(rf"^{PREFIXO}(\d+)$")
_PARADAS = set("""a o as os um uma uns umas de da do das dos e em no na nos nas por para pra com sem que se
ao aos como mais menos muito muita sao ser foi era esta este isso essa esse ele ela eles elas seu sua the of
and to in is are for on with figura fig imagem tabela pagina""".split())


def chave_de_figura(chave: str) -> bool:
    return bool(_CHAVE.match((chave or "").strip().lower()))


def pasta_figuras(pasta_material: Path) -> Path:
    return pasta_material / PASTA


def carregar(pasta_material: Path) -> list[dict]:
    arq = pasta_figuras(pasta_material) / "figuras.json"
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    pasta = pasta_figuras(pasta_material)
    return [f for f in dados if isinstance(f, dict) and (pasta / str(f.get("arquivo", ""))).is_file()]


def arquivo_da_chave(chave: str, pasta_material: Path) -> Path | None:
    """fig3 -> saida/<material>/figuras/fig3.png (ou None)."""
    chave = (chave or "").strip().lower()
    if not chave_de_figura(chave):
        return None
    for f in carregar(pasta_material):
        if f.get("chave") == chave:
            return pasta_figuras(pasta_material) / f["arquivo"]
    return None


# ----------------------------------------------------------------------------------------------
def extrair(material: Path, pasta_material: Path, log=print) -> list[dict]:
    """Tira as figuras do material e grava figuras/figuras.json. Nunca derruba a geração."""
    destino = pasta_figuras(pasta_material)
    if destino.exists():
        for velho in destino.iterdir():
            if velho.is_file():
                velho.unlink()
    destino.mkdir(parents=True, exist_ok=True)
    ext = material.suffix.lower()
    try:
        if ext == ".pdf":
            figs = _do_pdf(material, destino)
        elif ext in {".pptx", ".docx"}:
            figs = _do_zip(material, destino, "ppt/media/" if ext == ".pptx" else "word/media/")
        else:
            figs = []
    except Exception as e:  # PDF esquisito, imagem corrompida: segue sem figuras
        log(f"   não deu para tirar as imagens do material ({e}); o vídeo sai só com as de recursos/imagens.")
        figs = []
    (destino / "figuras.json").write_text(json.dumps(figs, ensure_ascii=False, indent=2), encoding="utf-8")
    if figs:
        log(f"   {len(figs)} imagem(ns) do material vão aparecer no vídeo.")
    return figs


def _salvar(pix, destino: Path, n: int) -> str:
    import pymupdf as fitz
    if pix.colorspace is not None and pix.colorspace.n not in (1, 3):  # CMYK etc.
        pix = fitz.Pixmap(fitz.csRGB, pix)
    if pix.alpha:  # fundo transparente some em cima do gameplay: põe a figura num papel branco
        with fitz.open() as tmp:
            pg = tmp.new_page(width=pix.width, height=pix.height)
            pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
            pg.insert_image(pg.rect, pixmap=pix)
            pix = pg.get_pixmap(alpha=False)
    nome = f"{PREFIXO}{n}.png"
    pix.save(str(destino / nome))
    return nome


def _contexto(pagina, ret) -> str:
    """O texto mais perto da figura (legenda embaixo, título em cima), até ~160 caracteres."""
    blocos = []
    for b in pagina.get_text("blocks"):
        x0, y0, x1, y1, txt = b[:5]
        txt = re.sub(r"\s+", " ", txt or "").strip()
        if not txt or b[6] != 0:
            continue
        dy = 0 if y1 >= ret.y0 and y0 <= ret.y1 else min(abs(y0 - ret.y1), abs(ret.y0 - y1))
        legenda = 0 if re.match(r"(?i)(fig|figura|imagem|tabela|gr[aá]fico)\b", txt) else 1
        blocos.append((legenda, dy, txt))
    blocos.sort()
    return " ".join(t for *_, t in blocos[:2])[:160]


def _do_pdf(material: Path, destino: Path) -> list[dict]:
    import pymupdf as fitz
    figs, vistos = [], set()
    with fitz.open(material) as doc:
        for pagina in doc:
            area_pag = abs(pagina.rect)
            for info in pagina.get_images(full=True):
                if len(figs) >= MAX_FIGURAS:
                    break
                xref = info[0]
                if xref in vistos:
                    continue
                vistos.add(xref)
                rets = pagina.get_image_rects(xref)
                ret = rets[0] if rets else pagina.rect
                if abs(ret) > area_pag * 0.9 and len(pagina.get_text("text").strip()) > 200:
                    continue  # imagem de fundo da página inteira com texto por cima
                try:
                    pix = fitz.Pixmap(doc, xref)
                    if info[1]:  # máscara de transparência (smask)
                        pix = fitz.Pixmap(pix, fitz.Pixmap(doc, info[1]))
                except Exception:
                    continue
                if min(pix.width, pix.height) < MIN_LADO or max(pix.width, pix.height) > 6 * min(pix.width, pix.height):
                    continue  # pequena demais ou uma faixa/linha decorativa
                if pix.colorspace is None:  # só uma máscara, sem cor
                    continue
                h = hashlib.md5(pix.samples).hexdigest()
                if h in vistos:
                    continue
                vistos.add(h)
                n = len(figs) + 1
                figs.append({"chave": f"{PREFIXO}{n}", "arquivo": _salvar(pix, destino, n),
                             "pagina": pagina.number + 1, "contexto": _contexto(pagina, ret)})
            figs += _graficos(pagina, destino, len(figs))
    return figs[:MAX_FIGURAS]


def _graficos(pagina, destino: Path, ja: int) -> list[dict]:
    """Gráficos e esquemas desenhados (vetor, sem imagem dentro): recorta a região e salva como foto."""
    import pymupdf as fitz
    if ja >= MAX_FIGURAS or pagina.get_images():
        return []
    try:
        desenhos = [d["rect"] for d in pagina.get_drawings() if d["rect"].width > 2 and d["rect"].height > 2]
    except Exception:
        return []
    if len(desenhos) < 12:  # poucas linhas = sublinhado, borda de tabela, moldura
        return []
    caixa = fitz.Rect(desenhos[0])
    for r in desenhos[1:]:
        caixa |= r
    pag = pagina.rect
    if abs(caixa) < abs(pag) * 0.06 or abs(caixa) > abs(pag) * 0.85 or caixa.width < pag.width * 0.25:
        return []
    caixa = (caixa + (-6, -6, 6, 6)) & pag
    pix = pagina.get_pixmap(clip=caixa, dpi=170, alpha=False)
    n = ja + 1
    return [{"chave": f"{PREFIXO}{n}", "arquivo": _salvar(pix, destino, n), "pagina": pagina.number + 1,
             "contexto": _contexto(pagina, caixa), "grafico": True}]


def _do_zip(material: Path, destino: Path, prefixo: str) -> list[dict]:
    import pymupdf as fitz

    def numero(nome: str) -> int:
        m = re.search(r"(\d+)", Path(nome).stem)
        return int(m.group(1)) if m else 0

    figs, vistos = [], set()
    with zipfile.ZipFile(material) as z:
        nomes = sorted((n for n in z.namelist() if n.startswith(prefixo)
                        and Path(n).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff"}),
                       key=numero)
        textos = _textos_slides(z) if prefixo.startswith("ppt") else {}
        for nome in nomes:
            dados = z.read(nome)
            h = hashlib.md5(dados).hexdigest()
            if h in vistos:
                continue
            vistos.add(h)
            try:
                pix = fitz.Pixmap(dados)
            except Exception:
                continue
            if min(pix.width, pix.height) < MIN_LADO or max(pix.width, pix.height) > 6 * min(pix.width, pix.height):
                continue
            if pix.colorspace is None:
                continue
            n = len(figs) + 1
            slide = textos.get(Path(nome).name, (0, ""))
            figs.append({"chave": f"{PREFIXO}{n}", "arquivo": _salvar(pix, destino, n),
                         "pagina": slide[0], "contexto": slide[1][:160]})
            if len(figs) >= MAX_FIGURAS:
                break
    return figs


def _textos_slides(z: zipfile.ZipFile) -> dict[str, tuple[int, str]]:
    """imagem -> (número do slide, texto do slide) a partir das relações de cada slide."""
    import html
    from .leitura import _texto_pptx
    out: dict[str, tuple[int, str]] = {}
    for nome in z.namelist():
        m = re.match(r"ppt/slides/_rels/slide(\d+)\.xml\.rels$", nome)
        if not m:
            continue
        n = int(m.group(1))
        try:
            texto = html.unescape(_texto_pptx(z.read(f"ppt/slides/slide{n}.xml").decode("utf-8", "ignore")))
        except KeyError:
            texto = ""
        texto = re.sub(r"\s+", " ", texto).strip()
        for alvo in re.findall(r'Target="\.\./media/([^"]+)"', z.read(nome).decode("utf-8", "ignore")):
            if alvo not in out or n < out[alvo][0]:
                out[alvo] = (n, texto)
    return out


# ----------------------------------------------------------------------------------------------
def _palavras(txt: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", normalizar(txt or "")) if w not in _PARADAS}


def lista_para_prompt(figs: list[dict]) -> str:
    linhas = []
    for f in figs:
        onde = f"página {f['pagina']}" if f.get("pagina") else "material"
        ctx = f.get("contexto") or "sem legenda"
        linhas.append(f"- {f['chave']} ({onde}{', gráfico' if f.get('grafico') else ''}): {ctx}")
    return "\n".join(linhas)


def dividir_por_episodio(figs: list[dict], plano: dict) -> list[list[dict]]:
    """Cada figura vai para o episódio cujos pontos mais se parecem com o texto em volta dela."""
    eps = plano.get("episodios") or []
    if not eps:
        return []
    grupos: list[list[dict]] = [[] for _ in eps]
    pontos = [_palavras(e.get("titulo", "") + " " + " ".join(e.get("pontos", []))) for e in eps]
    for i, f in enumerate(figs):
        ctx = _palavras(f.get("contexto", ""))
        notas = [len(ctx & p) for p in pontos]
        melhor = max(notas) if notas else 0
        if melhor:
            alvo = notas.index(melhor)
        else:  # sem pista: segue a ordem do material (começo do PDF -> primeiros episódios)
            alvo = min(len(eps) - 1, i * len(eps) // max(1, len(figs)))
        grupos[alvo].append(f)
    return grupos


def encaixar(falas: list, figs: list[dict]) -> int:
    """Garante que as figuras do episódio aparecem: troca chaves inválidas e põe as que sobraram
    nas falas mais parecidas (ou espalhadas). Devolve quantas figuras ficaram no roteiro."""
    validas = {f["chave"] for f in figs}
    for fala in falas:
        if chave_de_figura(fala.imagem) and fala.imagem not in validas:
            fala.imagem = ""
    usadas = {f.imagem for f in falas if f.imagem in validas}
    sobra = [f for f in figs if f["chave"] not in usadas]
    if not falas:
        return 0
    livres = [i for i, f in enumerate(falas) if not chave_de_figura(f.imagem)]
    for fig in sobra:
        if not livres:
            break
        ctx = _palavras(fig.get("contexto", ""))
        notas = [(len(ctx & _palavras(falas[i].texto)), i) for i in livres]
        nota, idx = max(notas, key=lambda t: (t[0], -t[1]))
        if not nota:  # espalha: a fala livre mais longe das figuras já postas (e não a do gancho)
            postas = [i for i, f in enumerate(falas) if chave_de_figura(f.imagem)]
            candidatas = [i for i in livres if i > 0] or livres
            idx = max(candidatas, key=lambda i: (min((abs(i - p) for p in postas), default=i), -i))
        falas[idx].imagem = fig["chave"]
        livres.remove(idx)
    return sum(1 for f in falas if f.imagem in validas)
