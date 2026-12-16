# DoomResume

Transforma um PDF (ou TXT, MD, DOCX) de estudo em vídeos curtos estilo doomscrolling: gameplay vertical no fundo, voz de IA narrando rápido, legendas gigantes palavra por palavra e memes pipocando na tela. Roda **100% local**, sem nenhuma API paga.

```
python gerar.py apostila.pdf
```

O resultado é uma **série** de vídeos de ~1 minuto que, juntos, cobrem o assunto inteiro do material ("Parte 1/7", "Parte 2/7"...). Com `--modo unico` sai um vídeo só, mais longo.

## Como funciona

| Etapa | Ferramenta local | Arquivo gerado em `saida/<material>/` |
|---|---|---|
| 1. Ler o material | PyMuPDF | `texto.txt` |
| 2. Resumir em tópicos | Ollama + Qwen3 14B | `topicos.json` |
| 3. Planejar a série cobrindo tudo | Ollama + Qwen3 14B | `plano.json` |
| 4. Escrever os roteiros no estilo escolhido | Ollama + Qwen3 14B | `roteiros/ep01.json`... |
| 5. Narrar | Kokoro TTS (voz PT-BR) | `ep01/narracao.wav` |
| 6. Sincronizar legendas palavra por palavra | faster-whisper | `ep01/palavras.json`, `legendas.ass` |
| 7. Montar o vídeo 1080x1920 | FFmpeg (NVENC na sua RTX) | `videos/01 - Titulo.mp4` |

Cada etapa salva o resultado e é pulada se já existir. Então você pode:

- rodar `--so-roteiro`, abrir `roteiros/ep03.json`, mudar as falas à mão e rodar de novo (ele só narra e monta);
- rodar `--refazer video` para sortear outro trecho de gameplay sem refazer roteiro e voz;
- rodar `--refazer narracao --voz pf_dora` para trocar a voz.

O LLM é descarregado da GPU antes da narração, então tudo cabe nos 12 GB da 3060.

## Instalação no Windows (uma vez só)

Passo a passo detalhado para instalar tudo em `F:\Programas\doomstudy`: veja [INSTALACAO_WINDOWS.md](INSTALACAO_WINDOWS.md). Resumo:

1. **Python 3.12** em [python.org](https://www.python.org/downloads/) (marque "Add to PATH"). O Kokoro ainda não suporta 3.13.
2. **FFmpeg**: no PowerShell, `winget install Gyan.FFmpeg`. Feche e abra o terminal depois.
3. **espeak-ng**: não precisa instalar, a voz já traz o dela junto com os pacotes do Python.
4. **Ollama**: instale em [ollama.com](https://ollama.com) e baixe o modelo:
   ```
   ollama pull qwen3:14b
   ```
5. **Projeto**, na pasta do código:
   ```
   py -V:3.12 -m venv .venv
   .venv\Scripts\activate
   python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
   python -m pip install -r requirements.txt
   ```
   Na primeira execução o Kokoro (~330 MB) e o Whisper `small` (~480 MB) são baixados automaticamente para a pasta `modelos/` dentro do projeto. Depois disso funciona offline.
6. **Gameplay**: coloque um ou mais vídeos longos (5 a 30 min) em `assets/gameplay/`. Minecraft parkour, Subway Surfers, GTA, Trackmania, qualquer coisa. Gravações suas evitam problemas de direitos autorais se for postar.
7. **Opcional**: músicas em `assets/musica/` e imagens/memes em `assets/imagens/`. O nome do arquivo é a palavra-chave que o roteiro usa (`chocado.png`, `celula.jpg`, `dinheiro.png`). Depois de gerar, cada `ep01/imagens_faltando.txt` lista as imagens que o roteiro pediu e não achou, para você ir montando sua coleção.

## Uso

```
python gerar.py apostila.pdf                          # série cobrindo tudo
python gerar.py apostila.pdf --modo unico             # um vídeo de ~2,5 min
python gerar.py apostila.pdf --episodios 5            # força 5 vídeos
python gerar.py apostila.pdf --estilo fofoca          # brainrot | fofoca | professor_maluco
python gerar.py apostila.pdf --voz pf_dora            # voz feminina
python gerar.py apostila.pdf --modelo qwen3:8b        # mais rápido, um pouco pior
python gerar.py apostila.pdf --so 2,3 --refazer video # remonta só os vídeos 2 e 3
```

Todas as opções (tamanho e cor da legenda, volume da música, duração dos vídeos, posição das imagens) ficam em `config.yaml`.

**Estilos novos**: crie um arquivo em `prompts/estilos/` descrevendo o tom (veja `brainrot.md`) e use `--estilo nome_do_arquivo`.

## Tempo esperado (RTX 3060 12 GB, Ryzen 5 5500)

Uma apostila de 20 páginas virando 8 vídeos deve levar uns 5 a 10 minutos: a maior parte é o Qwen3 escrevendo; narração e montagem levam segundos por vídeo.

## Interface (janela própria)

Dê dois cliques em **`Abrir DoomResume.vbs`** (abre sem janela de terminal; o registro fica em `interface.log`). `Abrir DoomResume.bat` faz o mesmo, e `python interface.py` abre mostrando o terminal. Abre uma janela com tudo o que a linha de comando faz:

- **Novo material:** arraste o PDF, escolha modelo, estilo, série ou vídeo único, quantidade, voz, personalidade, velocidade, música e escreva instruções livres para o roteiro.
- **Roteiros:** edite cada fala e a imagem dela antes de gerar. Ao editar, só aquela parte é narrada de novo.
- **Gerando:** etapas, tempo e registro ao vivo, com botão de parar.
- **Vídeos:** assista no formato de celular, troque o gameplay ou a voz de uma parte só, abra a pasta.
- **Personalidades:** perfis prontos e os seus, montados clicando em traços, emoções e arquétipos.
- **Vozes:** ouça, crie por descrição ou clone de uma gravação.

Precisa de `python -m pip install fastapi uvicorn pywebview` (já está no requirements.txt). Sem o pywebview ela abre no navegador. `python interface.py --navegador` força o navegador. As últimas escolhas ficam salvas em `interface.json`.

## Vozes (banco de vozes)

A narração usa o **Qwen3-TTS**, que fala português de forma natural e clona uma voz a partir de poucos segundos de áudio. Cada voz do banco é uma pasta em `vozes/<nome>/` com um `referencia.wav` (dá pra ouvir no Explorador).

```
python criar_vozes.py                 # cria as ~22 vozes do catálogo (narrador animado, vovô, fofoqueira, locutor de futebol...)
python criar_vozes.py --listar        # mostra quais existem
python criar_vozes.py --refazer gamer # não gostou do timbre? cada vez sai um diferente
python criar_vozes.py --nova pirata "Old Brazilian pirate captain, raspy and loud"
python criar_vozes.py --clonar minha_voz gravacao.m4a   # 8 a 20 s de fala limpa (só de quem autorizou)
python criar_vozes.py --amostra gamer --emocao "angry"  # frase de teste
python gerar.py apostila.pdf --voz vovo
```

## Personalidades do narrador

São 89 traços e emoções em 4 grupos (temperamento, emoção, arquétipos como tsundere/kuudere/vilão/pirata, e jeito de falar) e 21 perfis prontos. O perfil muda o **jeito de escrever** o roteiro e o **jeito de falar** da voz, mas nunca o conteúdo.

```
python perfis.py                   # lista os perfis
python perfis.py --tracos          # lista todos os traços e emoções
python perfis.py --ver tsundere    # mostra o que o perfil manda para o roteiro e para a voz
python perfis.py --criar "Meu chato" --tracos-ids rabugento,nerd --emocao tedio --intensidade 4 --ritmo rapido --bordao "Lá vem você"
python gerar.py apostila.pdf --perfil tsundere
python gerar.py apostila.pdf --instrucoes "use a gíria 'cringe' e termine chamando para a parte 2"
```

## Arquitetura (pensando nos personagens)

```
doomresume/
  leitura.py        extrai texto
  roteirista.py     resumo -> plano da série -> roteiros (prompts em prompts/)
  tts/              motores de voz: qwen (padrão), kokoro, piper, espeak (teste)
  vozes.py          banco de vozes (vozes/<nome>/referencia.wav)
  personalidades.py traços, emoções e perfis do narrador (prompts/personalidades.yaml)
  alinhamento.py    tempo de cada palavra (whisper ou proporcional)
  legendas.py       legendas .ass animadas
  visuals/          provedores de fundo: gameplay (pronto), personagens (fase 2)
  montagem.py       ffmpeg
  pipeline.py       junta tudo com cache por etapa
```

Para a fase 2, o roteiro ganha um campo `personagem` por fala, cada personagem tem a sua voz em `tts/`, e `visuals/personagens.py` desenha os personagens usando o tempo de cada fala. O resto do pipeline não muda.

## Teste sem GPU

Interface: `python tests/teste_interface.py` (servidor, roteiros, edição, vídeos e perfis, sem GPU).

`python tests/teste_ponta_a_ponta.py` roda o pipeline inteiro com um Ollama falso, voz do espeak e gameplay sintético. Serve para conferir a instalação do FFmpeg (esse teste precisa do espeak-ng instalado no sistema, o uso normal não).

## Problemas comuns

- **"Ollama não respondeu"**: abra o app do Ollama (ou rode `ollama serve`).
- **Kokoro sem som ou erro de fonema**: reinstale os pacotes com `python -m pip install --no-cache-dir --force-reinstall misaki[en]`.
- **Legendas sem a fonte Anton**: o FFmpeg precisa ter libass (a build do `winget install Gyan.FFmpeg` tem).
- **Whisper na GPU**: troque `legendas.dispositivo` para `cuda` só se tiver o cuDNN 9 instalado. Na CPU ele já é rápido para vídeos curtos.
- **PDF escaneado (só imagem)**: passe ele por um OCR antes, por exemplo `ocrmypdf`.

A fonte Anton é distribuída sob a SIL Open Font License (`fonts/OFL-Anton.txt`).
