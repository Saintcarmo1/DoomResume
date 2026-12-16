"""Gera legendas .ass no estilo "vídeo de IA": 1 a 3 palavras gigantes no meio da tela,
contorno preto grosso, palavra falada em destaque e um "pulo" quando o bloco aparece."""
from __future__ import annotations

from pathlib import Path

from .config import Secao
from .modelos import LETRAS, Palavra, Roteiro, quiz_valido
from .roteirista import limpar_fala, limpar_titulo


def _cor_ass(hexa: str) -> str:
    h = hexa.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}".upper()


def _cor_tag(hexa: str) -> str:
    h = hexa.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def _tempo(t: float) -> str:
    t = max(t, 0.0)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _escapar(txt: str) -> str:
    return txt.replace("\\", "").replace("{", "(").replace("}", ")")


def agrupar(palavras: list[Palavra], max_palavras: int, max_chars: int) -> list[list[Palavra]]:
    grupos: list[list[Palavra]] = []
    atual: list[Palavra] = []
    for p in palavras:
        tamanho = sum(len(x.texto) + 1 for x in atual) + len(p.texto)
        quebra_frase = atual and atual[-1].texto[-1:] in ".!?…:;,"
        if atual and (len(atual) >= max_palavras or tamanho > max_chars or quebra_frase):
            grupos.append(atual)
            atual = []
        atual.append(p)
    if atual:
        grupos.append(atual)
    return grupos


def _quebrar(txt: str, largura: int) -> str:
    linhas, atual = [], ""
    for p in txt.split():
        if atual and len(atual) + 1 + len(p) > largura:
            linhas.append(atual)
            atual = p
        else:
            atual = f"{atual} {p}".strip()
    if atual:
        linhas.append(atual)
    return "\\N".join(linhas)


def eventos_quiz(q: dict, ini: float, fim_pergunta: float, resp: float, fim: float, W: int, H: int, c_destaque: str,
                 maiusculas: bool) -> list[str]:
    """Cartão do quiz: pergunta em cima, 3 opções, contagem 3-2-1 e a certa em verde na resposta."""
    up = (lambda t: t.upper()) if maiusculas else (lambda t: t)
    verde = "&H5AD12E&"
    ev = [f"Dialogue: 2,{_tempo(ini)},{_tempo(fim)},Quiz,,0,0,{int(H * 0.16)},,"
          f"{{\\fad(150,200)\\c{c_destaque}}}{up('QUIZ!')}\\N{{\\c&HFFFFFF&}}{_quebrar(_escapar(up(q['pergunta'])), 22)}"]
    for i, op in enumerate(q["opcoes"]):
        yy = int(H * (0.50 + 0.085 * i))
        texto = _escapar(f"{LETRAS[i]}) {up(op)}")
        ev.append(f"Dialogue: 2,{_tempo(ini + 0.4 + 0.3 * i)},{_tempo(resp)},QuizOpcao,,0,0,0,,{{\\pos(110,{yy})\\fad(120,0)}}{texto}")
        cor = f"\\c{verde}\\fscx108\\fscy108" if i == q["correta"] else "\\alpha&H90&"
        ev.append(f"Dialogue: 2,{_tempo(resp)},{_tempo(fim)},QuizOpcao,,0,0,0,,{{\\pos(110,{yy}){cor}}}{texto}")
    # contagem regressiva no silêncio entre a pergunta e a resposta
    passo = max(0.25, (resp - fim_pergunta) / 3)
    for k, n in enumerate((3, 2, 1)):
        a = resp - passo * (3 - k)
        if a >= ini:
            ev.append(f"Dialogue: 3,{_tempo(a)},{_tempo(a + passo)},QuizNum,,0,0,0,,"
                      f"{{\\pos({W // 2},{int(H * 0.86)})\\fscx60\\fscy60\\t(0,120,\\fscx110\\fscy110)}}{n}")
    return ev


def gerar_ass(palavras: list[Palavra], roteiro: Roteiro, cfg: Secao, destino: Path,
              duracao_total: float) -> None:
    leg, vid = cfg.legendas, cfg.video
    W, H = int(vid.largura), int(vid.altura)
    branco, destaque = _cor_ass(leg.cor), _cor_ass(leg.cor_destaque)
    c_branco, c_destaque = _cor_tag(leg.cor), _cor_tag(leg.cor_destaque)
    x, y = W // 2, int(H * float(leg.altura))

    cabecalho = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,{leg.fonte},{leg.tamanho},{branco},{branco},&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,{leg.contorno},3,5,60,60,0,1
Style: Quiz,{leg.fonte},{int(leg.tamanho * 0.42)},{branco},{branco},&H00000000,&HA0000000,0,0,0,0,100,100,1,0,3,18,0,8,70,70,0,1
Style: QuizOpcao,{leg.fonte},{int(leg.tamanho * 0.4)},{branco},{branco},&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,{int(leg.contorno * 0.7)},3,4,110,70,0,1
Style: QuizNum,{leg.fonte},{int(leg.tamanho * 1.5)},{destaque},{destaque},&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,{leg.contorno},4,5,0,0,0,1
Style: Titulo,{leg.fonte},{int(leg.tamanho * 0.72)},{destaque},{destaque},&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,{int(leg.contorno * 0.8)},3,8,80,80,{int(H * 0.06)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    eventos = []
    if leg.titulo_no_inicio:
        titulo = limpar_titulo(roteiro.titulo)
        titulo = _escapar(titulo.upper() if leg.maiusculas else titulo)
        if roteiro.total > 1:
            titulo = f"PARTE {roteiro.numero}/{roteiro.total}\\N{titulo}"
        eventos.append(f"Dialogue: 1,{_tempo(0)},{_tempo(min(3.0, duracao_total))},Titulo,,0,0,0,,"
                       f"{{\\fad(120,250)}}{titulo}")

    # quiz: as palavras dele não viram legenda gigante, viram o cartão com a pergunta e as opções
    pergunta = next((f for f in roteiro.falas if f.tipo == "quiz_pergunta"), None)
    resposta = next((f for f in roteiro.falas if f.tipo == "quiz_resposta"), None)
    q = quiz_valido(roteiro.quiz)
    if pergunta and resposta and q:
        palavras = [p for p in palavras if p.inicio < pergunta.inicio - 0.05]
        eventos += eventos_quiz(q, pergunta.inicio, pergunta.fim, resposta.inicio, min(duracao_total, resposta.fim + 1.0), W, H,
                                _cor_tag(leg.cor_destaque), bool(leg.maiusculas))

    # diálogo: quem pergunta fala com outra cor
    c_b = _cor_tag(leg.get("cor_dialogo") or "#7FE3FF")
    falas_b = [(f.inicio, f.fim) for f in roteiro.falas if f.quem == "b"]

    def cor_base(t: float) -> str:
        return c_b if any(a - 0.05 <= t < b for a, b in falas_b) else c_branco

    grupos = agrupar(palavras, int(leg.max_palavras), int(leg.max_caracteres))
    for gi, grupo in enumerate(grupos):
        fim_grupo = grupos[gi + 1][0].inicio if gi + 1 < len(grupos) else grupo[-1].fim + 0.3
        fim_grupo = max(fim_grupo, grupo[-1].fim)
        textos = [_escapar(t.upper() if leg.maiusculas else t)
                  for t in (limpar_fala(p.texto) or p.texto for p in grupo)]
        c_base = cor_base(grupo[0].inicio + 0.01)
        for wi, p in enumerate(grupo):
            ini = p.inicio if wi else grupo[0].inicio
            fim = grupo[wi + 1].inicio if wi + 1 < len(grupo) else fim_grupo
            if fim <= ini:
                continue
            partes = [f"{{\\c{c_destaque}}}{t}{{\\c{c_base}}}" if k == wi else t
                      for k, t in enumerate(textos)]
            pulo = "\\fscx70\\fscy70\\t(0,70,\\fscx112\\fscy112)\\t(70,130,\\fscx100\\fscy100)" if wi == 0 else ""
            eventos.append(f"Dialogue: 0,{_tempo(ini)},{_tempo(fim)},Fala,,0,0,0,,"
                           f"{{\\pos({x},{y})\\c{c_base}{pulo}}}{' '.join(partes)}")

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(cabecalho + "\n".join(eventos) + "\n", encoding="utf-8")
