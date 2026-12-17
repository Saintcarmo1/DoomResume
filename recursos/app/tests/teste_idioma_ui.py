"""Teste da interface em inglês (i18n.js + i18n_en.js), sem navegador: roda o tradutor no Node.

Confere que o dicionário carrega, que os modelos com "{}" e os plurais funcionam e que textos
desconhecidos (o que a pessoa escreveu) ficam como estão.

  python recursos/app/tests/teste_idioma_ui.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "doomresume" / "gui" / "web"

CASOS = {
    "Novo material": "New material",
    "  Gerar vídeos ": "  Generate videos ",
    "TEMPERAMENTO": "TEMPERAMENT",
    "🧠 Brainrot clássico": "🧠 Classic brainrot",
    "Parte 2 · 1 min 03 s · vídeo pronto": "Part 2 · 1 min 03 s · video ready",
    "3 páginas · 12 mil caracteres · 1 roteiro já escrito": "3 pages · 12k characters · 1 script already written",
    "série de 1 vídeo": "series of 1 video",
    "série de 4 vídeos": "series of 4 videos",
    "Escrevendo roteiro 2/5...": "Writing script 2/5...",
    "Faltam 2 coisas antes de gerar vídeos. Resolva e clique em Verificar de novo.":
        "2 things are missing before you can generate videos. Fix them and click Check again.",
    "1,12×": "1.12×",
    "Mano, sua planta de vaso é uma usina solar.": "Mano, sua planta de vaso é uma usina solar.",
    "Apagar a luz do quarto": "Apagar a luz do quarto",  # modelo "@Apagar {}" só vale em dicas
    "3 de 8": "3 of 8",
}
ATRIBUTOS = {"Apagar fala 3": "Delete line 3", "Tirar Fotossíntese dos Recentes": "Remove Fotossíntese from Recent"}

JS = """
global.window = {}; global.navigator = {};
global.localStorage = { getItem: () => "en", setItem() {} };
global.document = { addEventListener() {} };
global.MutationObserver = class {};
window.confirm = () => true; window.alert = () => {};
require(process.argv[1] + "/i18n_en.js"); require(process.argv[1] + "/i18n.js");
const casos = JSON.parse(process.argv[2]);
const saida = {};
for (const pt of Object.keys(casos)) saida[pt] = window.I18N.traduzir(pt);
for (const pt of Object.keys(JSON.parse(process.argv[3]))) saida["@" + pt] = window.I18N.traduzir(pt, true);
for (const [pt, en] of Object.entries(window.I18N_EN)) {
  const a = (pt.match(/\\{\\}/g) || []).length, b = (en.match(/\\{\\d*\\}/g) || []).length;
  if (a !== b) saida["ERRO " + pt] = `${a} lacunas no português, ${b} no inglês`;
}
console.log(JSON.stringify(saida));
"""


def main() -> None:
    if not shutil.which("node"):
        print("PULADO: precisa do Node.js")
        return
    r = subprocess.run(["node", "-e", JS, str(WEB), json.dumps(CASOS), json.dumps(ATRIBUTOS)], capture_output=True, text=True,
                       encoding="utf-8", check=True)
    saida = json.loads(r.stdout)
    erros = [f"{k}: {v}" for k, v in saida.items() if k.startswith("ERRO ")]
    erros += [f"{pt!r} virou {saida[pt]!r}, esperado {en!r}" for pt, en in CASOS.items() if saida[pt] != en]
    erros += [f"@{pt!r} virou {saida['@' + pt]!r}, esperado {en!r}" for pt, en in ATRIBUTOS.items() if saida["@" + pt] != en]
    if erros:
        print("\n".join(erros))
        sys.exit(1)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert html.index("i18n_en.js") < html.index("i18n.js") < html.index("app.js"), "ordem dos scripts"
    assert 'data-lingua="en"' in html
    print(f"OK idioma da interface: {len(CASOS) + len(ATRIBUTOS)} casos")


if __name__ == "__main__":
    main()
