# DoomResume

Transforma um PDF (ou TXT, MD, DOCX) de estudo em vídeos curtos estilo doomscrolling: gameplay vertical no fundo, voz de IA narrando rápido, legendas gigantes palavra por palavra e memes pipocando na tela. Roda **100% local**, sem nenhuma API paga.

O resultado é uma **série** de vídeos de ~1 minuto que, juntos, cobrem o assunto inteiro do material ("Parte 1/7", "Parte 2/7"...), ou um vídeo único mais longo.

## A pasta do programa

```
doomstudy\
├── DoomResume.exe     dois cliques para abrir
├── saida\             os vídeos prontos (uma pasta por material)
└── recursos\          todo o resto
    ├── gameplay\      seus vídeos de fundo (mp4, mkv, webm, mov)
    ├── musica\        músicas de fundo (opcional)
    ├── imagens\       memes e imagens; o nome do arquivo é a palavra-chave
    ├── vozes\         banco de vozes (cada voz é uma pasta com referencia.wav)
    ├── personalidades\  personalidades do narrador que você criou
    ├── modelos\       as IAs baixadas (vários GB, baixam uma vez só)
    ├── config.yaml    as SUAS configurações (só o que você mudou)
    ├── docs\          guia de instalação
    └── app\           o código do programa (não precisa mexer)
```

O que é seu (vídeos, vozes, gameplay, modelos, `config.yaml`) fica fora do git: as atualizações nunca apagam nem baixam isso de novo.

## Abrir

Dê dois cliques em **`DoomResume.exe`**. Dica: botão direito nele > **Enviar para > Área de trabalho (criar atalho)**.

O `.exe` é um lançador pequeno: ele abre a interface com o Python já instalado no PC, sem janela de terminal. O registro fica em `recursos\interface.log`. Se o Python estiver num lugar diferente do normal, escreva o caminho do `pythonw.exe` na primeira linha de um arquivo `recursos\python.txt`.

Para ver o terminal enquanto usa (bom para achar erros), rode na pasta do programa:
```
python recursos\app\interface.py
```
Com `--navegador` ela abre no navegador em vez da janela própria.

## Atualizar

O programa procura versão nova sozinho ao abrir (e a cada 30 minutos). Para procurar na hora, clique em **Procurar atualizações**, ao lado do número da versão, no pé da barra lateral. Quando houver versão nova, aparece o botão **Atualizar**: um clique baixa só os arquivos de código que mudaram (alguns KB), reinstala bibliotecas só se a lista delas mudou e reabre o programa.

Só chegam por aí as **versões publicadas** (as [releases](https://github.com/Saintcarmo1/doomstudy/releases) do GitHub). O que ainda está em desenvolvimento no main não aparece até virar uma versão.

## A interface

- **Novo material:** arraste o PDF, escolha modelo, estilo, série ou vídeo único, quantidade, voz, personalidade, velocidade, música e escreva instruções livres para o roteiro.
- **Roteiros:** edite cada fala e a imagem dela antes de gerar. Ao editar, só aquela parte é narrada de novo.
- **Gerando:** etapas, tempo e registro ao vivo, com botão de parar.
- **Vídeos:** assista no formato de celular, troque o gameplay ou a voz de uma parte só, abra a pasta.
- **Personalidades:** perfis prontos e os seus, montados clicando em traços, emoções e arquétipos.
- **Vozes:** ouça, crie por descrição ou clone de uma gravação.

As últimas escolhas da tela ficam salvas em `recursos\interface.json`.

## Como funciona

| Etapa | Ferramenta local | Arquivo gerado em `saida\<material>\` |
|---|---|---|
| 1. Ler o material | PyMuPDF | `texto.txt` |
| 2. Resumir em tópicos | Ollama + Qwen3 14B | `topicos.json` |
| 3. Planejar a série cobrindo tudo | Ollama + Qwen3 14B | `plano.json` |
| 4. Escrever os roteiros no estilo escolhido | Ollama + Qwen3 14B | `roteiros\ep01.json`... |
| 5. Narrar | Qwen3-TTS (banco de vozes) ou Kokoro | `ep01\narracao.wav` |
| 6. Sincronizar legendas palavra por palavra | faster-whisper | `ep01\palavras.json`, `legendas.ass` |
| 7. Montar o vídeo 1080x1920 | FFmpeg (NVENC na RTX) | `videos\01 - Titulo.mp4` |

Cada etapa salva o resultado e é pulada se já existir: dá para editar um roteiro e só narrar e montar de novo, ou trocar só o gameplay. O LLM é descarregado da GPU antes da narração, então tudo cabe nos 12 GB da 3060.

## Configurações

Todas as opções, explicadas, estão em `recursos\app\config_padrao.yaml` (tamanho e cor da legenda, volume da música, duração dos vídeos, modelo, voz...). **Não edite esse arquivo**: ele é substituído nas atualizações. Para mudar algo, copie a linha com o nome da seção para `recursos\config.yaml` e troque o valor lá. Exemplo:

```yaml
roteiro:
  modelo: qwen3:8b
legendas:
  cor_destaque: "#00FF88"
```

**Estilos novos de roteiro**: crie um arquivo em `recursos\app\prompts\estilos\` descrevendo o tom (veja `brainrot.md`).

## Linha de comando (opcional)

Tudo o que a interface faz também roda pelo terminal, na pasta do programa:

```
python recursos\app\gerar.py apostila.pdf                          # série cobrindo tudo
python recursos\app\gerar.py apostila.pdf --modo unico             # um vídeo de ~2,5 min
python recursos\app\gerar.py apostila.pdf --episodios 5 --estilo fofoca --voz vovo
python recursos\app\gerar.py apostila.pdf --perfil tsundere --instrucoes "termine chamando para a parte 2"
python recursos\app\gerar.py apostila.pdf --so 2,3 --refazer video # remonta só os vídeos 2 e 3

cd recursos\app && python -m doomresume.instalacao   # instala o motor de vozes sem trocar o torch com CUDA
python recursos\app\criar_vozes.py                 # cria as ~22 vozes do catálogo
python recursos\app\criar_vozes.py --listar
python recursos\app\criar_vozes.py --nova pirata "Old Brazilian pirate captain, raspy and loud"
python recursos\app\criar_vozes.py --clonar minha_voz gravacao.m4a   # 8 a 20 s de fala limpa (só de quem autorizou)

python recursos\app\perfis.py                      # lista as personalidades
python recursos\app\perfis.py --ver tsundere
```

## Para quem mexe no código

```
recursos\app\
├── interface.py, gerar.py, criar_vozes.py, perfis.py   pontos de entrada
├── config_padrao.yaml
├── doomresume\
│   ├── config.py         caminhos (APP, RECURSOS, RAIZ) e leitura do config
│   ├── inicio.py         prepara o ambiente e move o layout antigo das pastas
│   ├── atualizacao.py    procurar/instalar versões publicadas (tags vX.Y.Z) + pip só se precisar
│   ├── leitura.py        extrai texto
│   ├── roteirista.py     resumo -> plano da série -> roteiros
│   ├── tts\              motores de voz: qwen (padrão), kokoro, piper, espeak (teste)
│   ├── vozes.py          banco de vozes
│   ├── personalidades.py traços, emoções e perfis do narrador
│   ├── alinhamento.py    tempo de cada palavra (whisper ou proporcional)
│   ├── legendas.py       legendas .ass animadas
│   ├── visuals\          fundo: gameplay (pronto), personagens (fase 2)
│   ├── montagem.py       ffmpeg
│   ├── pipeline.py       junta tudo com cache por etapa
│   └── gui\              servidor local (FastAPI) + tela (HTML/CSS/JS) em janela pywebview
├── prompts\              prompts do roteiro, estilos e catálogo de personalidades
├── fontes\               fonte Anton das legendas
├── lancador\             código do DoomResume.exe (C) e o ícone
└── tests\
```

Testes sem GPU (precisam do FFmpeg e do espeak-ng no sistema):
```
python recursos\app\tests\teste_ponta_a_ponta.py   # pipeline inteiro com Ollama falso
python recursos\app\tests\teste_interface.py       # servidor, roteiros, edição, vídeos, perfis
python recursos\app\tests\teste_vozes_perfis.py    # banco de vozes e personalidades
python recursos\app\tests\teste_instalacao.py     # instalador do motor de vozes e download dos modelos
python recursos\app\tests\teste_organizacao.py     # migração das pastas antigas e atualização
```

Publicar uma versão nova (é o que faz o botão Atualizar aparecer nos PCs):
1. Troque `__version__` em `recursos/app/doomresume/__init__.py` (ex. `0.3.0`) e junte no main.
2. Crie a tag anotada com as notas, uma por linha (são elas que aparecem no aviso de atualização):
   `git tag -a v0.3.0 -m "DoomResume 0.3.0" -m "- Pacote de vozes novo"` e `git push origin v0.3.0`.
3. Crie a release no GitHub a partir dessa tag, com as mesmas notas.

## Problemas comuns

- **"Ollama não respondeu"**: abra o app do Ollama (ou rode `ollama serve`).
- **O DoomResume.exe avisa que fechou com erro**: o motivo está no fim de `recursos\interface.log`.
- **Legendas sem a fonte Anton**: o FFmpeg precisa ter libass (a build do `winget install Gyan.FFmpeg` tem).
- **Whisper na GPU**: troque `legendas.dispositivo` para `cuda` só se tiver o cuDNN 9 instalado. Na CPU ele já é rápido para vídeos curtos.
- **PDF escaneado (só imagem)**: passe ele por um OCR antes, por exemplo `ocrmypdf`.

A fonte Anton é distribuída sob a SIL Open Font License (`recursos\app\fontes\OFL-Anton.txt`).
