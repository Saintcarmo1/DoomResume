"""Modo para placas de 8 e 6 GB: o perfil troca os modelos padrão, mas nunca o que o usuário escolheu."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doomresume import desempenho as D
from doomresume.config import carregar


def com_vram(gb):
    D._vram_total.clear()
    D._vram_total.append(gb)


def main():
    assert [D.placa_para(x) for x in (None, 24, 12, 11.6, 8, 7.8, 6, 4, 3)] == [12, 24, 12, 12, 8, 8, 6, 3, 3]

    com_vram(12.0)
    c = carregar()
    assert c.roteiro.modelo == "gemma4:12b" and "1.7B" in c.narracao.qwen_modelo and D.vram_voz(c) == 5.0

    com_vram(8.0)
    c = carregar()
    assert c.roteiro.modelo == "gemma4:e4b-it-qat" and c.roteiro.modelo_visao == "gemma4:e4b-it-qat"
    assert "1.7B" in c.narracao.qwen_modelo and c.desempenho.placa_aplicada == 8

    com_vram(6.0)
    c = carregar()
    assert c.roteiro.modelo == "gemma4:e4b-it-qat" and "0.6B-Base" in c.narracao.qwen_modelo
    assert c.roteiro.contexto == 6144 and D.vram_voz(c) == 3.0
    assert "VoiceDesign" in c.narracao.qwen_design  # criar vozes continua com o 1.7B (só uma vez)

    # o que o usuário escolheu (config.yaml ou a tela) não é trocado
    c = carregar(sobrescrever={"roteiro": {"modelo": "qwen3:14b"}})
    assert c.roteiro.modelo == "qwen3:14b" and "0.6B" in c.narracao.qwen_modelo
    # escolher a placa à mão vence o automático
    c = carregar(sobrescrever={"desempenho": {"placa": "12"}})
    assert c.roteiro.modelo == "gemma4:12b" and "1.7B" in c.narracao.qwen_modelo
    c = carregar(sobrescrever={"desempenho": {"placa": 8}})
    assert c.desempenho.placa_aplicada == 8

    # interface: placa guardada nas preferências vale para tudo; trocar de placa esquece o modelo salvo
    import doomresume.gui.servidor as S
    S.PREFERENCIAS = Path(tempfile.mkdtemp()) / "interface.json"
    S.PREFERENCIAS.write_text(json.dumps({"modelo": "gemma4:12b", "modelos_1_0": True, "placa": "auto"}))
    com_vram(12.0)
    S.salvar_preferencias(S.Opcoes(placa="6"))
    prefs = json.loads(S.PREFERENCIAS.read_text())
    assert prefs["placa"] == "6" and "modelo" not in prefs, prefs
    c = S.carregar()
    assert c.desempenho.placa_aplicada == 6 and c.roteiro.modelo == "gemma4:e4b-it-qat"
    c = S.montar_config(S.Opcoes(placa="12"))
    assert c.desempenho.placa_aplicada == 12
    com_vram(24.0)
    assert carregar().roteiro.modelo == "gemma4:26b"
    com_vram(4.0)
    c = carregar()
    assert c.roteiro.modelo == "gemma4:e2b-it-qat" and c.narracao.design_dispositivo == "cpu"
    # personalizado: nada é trocado
    c = carregar(sobrescrever={"desempenho": {"placa": "personalizado"}})
    assert c.roteiro.modelo == "gemma4:12b" and c.desempenho.placa_aplicada == "personalizado"
    c = carregar(sobrescrever={"desempenho": {"placa": "personalizado"},
                               "narracao": {"qwen_modelo": "Qwen/Qwen3-TTS-12Hz-0.6B-Base"}})
    assert D.vram_voz(c) == 3.0
    # o instalador grava o perfil no config.yaml sem perder o resto
    import yaml
    f = Path(tempfile.mkdtemp()) / "config.yaml"
    f.write_text("legendas:\n  cor_destaque: '#00FF88'\n", encoding="utf-8")
    D.salvar_placa_no_config("personalizado", "qwen3.5:9b", "0.6B", True, arquivo=f)
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    assert d["desempenho"]["placa"] == "personalizado" and d["roteiro"]["modelo_visao"] == "qwen3.5:9b"
    assert d["narracao"] == {"qwen_modelo": "Qwen/Qwen3-TTS-12Hz-0.6B-Base", "design_dispositivo": "cpu"}
    D.salvar_placa_no_config("8", arquivo=f)
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    assert d == {"legendas": {"cor_destaque": "#00FF88"}, "desempenho": {"placa": 8}}, d
    print("OK placas de 24, 12, 8, 6 e 3 GB e personalizado")


if __name__ == "__main__":
    main()
