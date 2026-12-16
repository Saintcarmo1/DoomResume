"""Desenha o ícone do DoomResume (o mesmo "D" amarelo da barra lateral) em icone.ico e icone.png.

    python gerar_icone.py      (precisa do Pillow; roda uma vez, o .ico já vem pronto no git)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
FONTE = AQUI.parent / "fontes" / "Anton-Regular.ttf"
AMARELO, PRETO = (255, 230, 0, 255), (17, 17, 17, 255)


def desenhar(lado: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    m = int(lado * 0.10)
    quadro = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(quadro)
    raio = int(lado * 0.24)
    sombra = int(lado * 0.045)
    d.rounded_rectangle((m, m + sombra, lado - m, lado - m + sombra), raio, fill=PRETO)  # sombra dura
    d.rounded_rectangle((m, m, lado - m, lado - m), raio, fill=AMARELO)
    fonte = ImageFont.truetype(str(FONTE), int(lado * 0.62))
    caixa = d.textbbox((0, 0), "D", font=fonte)
    x = (lado - (caixa[2] - caixa[0])) / 2 - caixa[0]
    y = (lado - (caixa[3] - caixa[1])) / 2 - caixa[1]
    d.text((x, y), "D", font=fonte, fill=PRETO)
    img.alpha_composite(quadro.rotate(6, resample=Image.BICUBIC, center=(lado / 2, lado / 2)))
    return img


if __name__ == "__main__":
    grande = desenhar()
    grande.save(AQUI / "icone.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    grande.resize((128, 128), Image.LANCZOS).save(AQUI / "icone.png")  # usado no README
    print("icone.ico pronto")
