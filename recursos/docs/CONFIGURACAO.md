# Configurações, placas de vídeo e atualizações

## Configurações

A maior parte se ajusta pelas telas. O resto (tamanho e cor da legenda, volume da música, duração dos vídeos, modelo do Whisper, hashtags fixas dos posts, aviso do Windows...) está explicado em `recursos\app\config_padrao.yaml`.

Não edite esse arquivo, porque ele é substituído nas atualizações. Para mudar algo, copie a linha, com o nome da seção, para `recursos\config.yaml` e troque o valor lá:

```yaml
roteiro:
  modelo: qwen3.5:9b      # alternativa mais leve
legendas:
  cor_destaque: "#00FF88"
```

As últimas escolhas feitas nas telas ficam em `recursos\interface.json`.

### Placas de vídeo e modelos

Os modelos rodam um de cada vez na placa (primeiro o que escreve, depois a voz). O perfil escolhe os maiores que cabem na sua placa. **Automático** (padrão) olha a memória da placa. Troque em **Opções avançadas > Placa de vídeo**, no instalador ou com `desempenho: placa:` no `config.yaml`.

| Perfil | Roteiros e fotos (Ollama) | Voz (Qwen3-TTS) | Falas narradas de uma vez |
|---|---|---|---|
| 3 a 4 GB | `gemma4:e2b-it-qat` | 0.6B; criar vozes vai no processador | 1 |
| 6 GB | `gemma4:e4b-it-qat` | 0.6B | 2 |
| 8 GB | `gemma4:e4b-it-qat` | 1.7B | 3 |
| 12 GB (padrão, RTX 3060) | `gemma4:12b` | 1.7B | 4 |
| 24 GB ou mais | `gemma4:26b` | 1.7B | 8 |
| Personalizado | o que estiver no `config.yaml` ou na tela | idem | `narracao: lote:` |

O que você mesmo escreveu no `config.yaml` sempre vale mais que o perfil. As legendas usam o faster-whisper `large-v3-turbo` no processador em todos os perfis. Quem usava o `qwen3:14b` só porque era o padrão passa para o Gemma 4 na primeira abertura da 1.0.

## Atualizações

O DoomResume procura versão nova ao abrir e a cada 30 minutos. Para procurar na hora, clique em **Procurar atualizações** no pé da barra lateral. Quando houver versão nova, aparece o botão **Atualizar** com as novidades.

- Ele baixa só os arquivos de código que mudaram.
- Se a versão nova trouxer bibliotecas novas, o programa fecha, instala numa janela própria (sem trocar o torch da placa de vídeo) e abre de novo.
- Só chegam por aí as **versões publicadas** nas [releases](https://github.com/Saintcarmo1/doomresume/releases). O que ainda está em desenvolvimento não aparece.

## Linha de comando

Tudo o que as telas fazem também roda pelo terminal, na pasta do programa:

```
python recursos\app\gerar.py apostila.pdf                          # série cobrindo tudo
python recursos\app\gerar.py apostila.pdf --modo unico             # um vídeo de ~2,5 min
python recursos\app\gerar.py apostila.pdf --episodios 5 --estilo fofoca --voz vovo
python recursos\app\gerar.py apostila.pdf --perfil tsundere --instrucoes "termine chamando para a parte 2"
python recursos\app\gerar.py apostila.pdf --so-roteiro             # para depois dos roteiros
python recursos\app\gerar.py apostila.pdf --so 2,3 --refazer video # remonta só os vídeos 2 e 3

python recursos\app\criar_vozes.py --listar
python recursos\app\criar_vozes.py --nova pirata "Old Brazilian pirate captain, raspy and loud"
python recursos\app\criar_vozes.py --clonar minha_voz gravacao.m4a   # só a sua voz ou com permissão da pessoa

python recursos\app\perfis.py                    # lista as personalidades
python recursos\app\perfis.py --ver tsundere
```

---
[← Voltar ao README](../../README.md)
