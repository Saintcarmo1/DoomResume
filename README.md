<p align="center">
  <img src="recursos/app/lancador/icone.png" width="96" alt="">
</p>

<h1 align="center">DoomResume</h1>

<p align="center">
  Transforma material de estudo em vídeos curtos no estilo doomscrolling.<br>
  <b>Versão 1.3.1</b> · 100% local · Windows + placa NVIDIA de 3 a 24 GB
</p>

---

Você entrega um PDF (ou Word, PowerPoint, TXT, MD, fotos do caderno ou o link de uma página) e o DoomResume devolve uma **série de vídeos verticais de ~1 minuto** que, juntos, cobrem o assunto inteiro: gameplay no fundo, uma voz de IA narrando rápido, legendas gigantes palavra por palavra e memes pipocando na tela. Também dá para pedir um vídeo único mais longo.

Tudo roda no seu PC: nenhuma API paga, nenhum arquivo sai da máquina.

## Sumário

- [Tutorial completo (PDF)](recursos/docs/Tutorial%20DoomResume.pdf)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Primeiro uso](#primeiro-uso)
- [As telas](#as-telas)
- [Favoritos e estilos de roteiro](#favoritos-e-estilos-de-roteiro)
- [A pasta do programa](#a-pasta-do-programa)
- [Configurações](#configurações)
- [Atualizações](#atualizações)
- [Problemas comuns](#problemas-comuns)
- [Linha de comando](#linha-de-comando)
- [Para quem mexe no código](#para-quem-mexe-no-código)
- [Licença e créditos](#licença-e-créditos)

## Requisitos

| | Recomendado | PC onde foi testado |
|---|---|---|
| Sistema | Windows 10 ou 11 | Windows |
| Placa de vídeo | NVIDIA com 12 GB (funciona de 3 a 24 GB, veja [Placas de vídeo](#placas-de-vídeo-e-modelos)) | RTX 3060 12 GB |
| Memória | 32 GB | 32 GB DDR4, Ryzen 5 5500 |
| Espaço livre | uns 25 GB (modelos de IA) | NVMe externo |
| Programas | Python 3.12, FFmpeg, Ollama e Git | |

## Instalação

**Com o instalador (recomendado):** baixe o **`DoomResume-Setup-X.Y.Z.exe`** na última versão em [Releases](https://github.com/Saintcarmo1/doomresume/releases) e abra. Ele vai por etapas:

1. **Pasta** do programa (padrão: `%LOCALAPPDATA%\Programs\DoomResume`; escolha um disco com uns 30 GB livres). **Tudo fica nela:** um Python próprio com as bibliotecas de IA (`recursos\python`), Git, FFmpeg e Ollama quando o PC não tem (`recursos\programas`), os modelos do Ollama, das vozes e do Whisper (`recursos\modelos`) e os vídeos (`saida`). O cache de downloads do pip é apagado no fim. O que já estiver instalado no PC é reaproveitado, e os modelos que o Ollama já tem continuam onde estão.
2. **Placa de vídeo:** ele encontra a sua e indica o perfil (3–4, 6, 8, 12 ou 24 GB). Em **Personalizado** você digita qualquer modelo do Ollama e escolhe a voz 1.7B ou 0.6B.
3. **O que instalar:** baixar já o modelo de IA do perfil e criar o atalho na Área de trabalho.
4. **Instalação:** uma janela mostra cada passo (Python, Git, FFmpeg, Ollama, torch com a placa, bibliotecas, modelo, permissões e atalhos).
5. **Concluir:** abre o DoomResume e, se quiser, o tutorial em PDF.

Não precisa de Administrador. Para atualizar, use o botão **Atualizar** do programa ou rode o instalador novo na mesma pasta: vídeos, vozes e configurações ficam como estão. Para desinstalar, vá em **Configurações do Windows > Aplicativos**; ele pergunta se apaga também os seus vídeos e modelos.

**Sem instalador:**

1. Baixe o código (`.zip` da Release ou `git clone https://github.com/Saintcarmo1/doomresume`) e coloque a pasta onde quiser, por exemplo `F:\Programas\DoomResume`.
2. Dê dois cliques no **`DoomResume.exe`**. Se faltar o Python, ele oferece **instalar tudo**: uma janela instala o Python, o Git, o FFmpeg, o Ollama, o torch com a placa de vídeo, as bibliotecas e o modelo de IA (uns 9 GB), cria os atalhos com o ícone na Área de trabalho e no Menu Iniciar e abre o programa no fim. Não precisa de Administrador.
3. Para rodar o instalador de novo (por exemplo, para consertar algo), use **Verificar o PC > Instalar o que falta**, ou clique com o botão direito em `recursos\app\instalador\instalar.ps1` > **Executar com o PowerShell**. O que já está instalado fica como está; o registro fica em `recursos\instalador.log`.

O passo a passo manual, com os comandos, continua em **[recursos/docs/INSTALACAO_WINDOWS.md](recursos/docs/INSTALACAO_WINDOWS.md)**.

## Primeiro uso

1. **Abra o `DoomResume.exe`.** Dica: clique nele com o botão direito e escolha **Enviar para > Área de trabalho** para criar um atalho.
2. **Prepare as vozes** na página **Vozes**. Isso é feito uma vez só, em três passos com botão: instalar o motor de vozes, baixar os modelos (uns 9 GB) e criar as 22 vozes do catálogo. Ouça as vozes e escolha a sua.
3. **Coloque gameplay** na página **Biblioteca** (botão **+ Adicionar** ou arrastando para a janela): um ou mais vídeos de 5 a 30 minutos, de qualquer jogo. Vídeo horizontal também serve, porque o programa corta o meio. Músicas e memes são opcionais e entram pelas abas da mesma página.
4. Clique em **Verificar o PC**, no pé da barra lateral, e resolva o que estiver em vermelho. Ele abre sozinho na primeira vez e sempre que falta algo.
5. Em **Novo material**, arraste o PDF, escolha um favorito (ou abra **Opções avançadas**) e clique em **Escrever e revisar roteiros**.
6. Em **Roteiros**, revise o texto e as imagens e clique em **Gerar vídeos**.
7. Assista em **Vídeos**. Os arquivos ficam em `saida\<nome do material>\videos\`.

Para gerar sem revisar, use **⚡ Gerar rápido** na tela Novo material. Na primeira vez um **tutorial rápido** mostra cada parte da tela; ele fica no pé da barra lateral para ver de novo.

**Vários materiais de uma vez:** arraste vários arquivos (ou escolha vários) na tela Novo material. Cada um entra na fila com as opções da tela e é gerado um depois do outro. Qualquer pedido feito enquanto algo está rodando também entra na fila. Quando cada um termina, aparece um aviso do Windows (dá para desligar com `avisos: notificacao: false` no `config.yaml`).

> Uma apostila de uns 35 mil caracteres leva cerca de 10 minutos para virar roteiro com o Gemma 4 12B. A narração e a montagem levam segundos por vídeo.

## As telas

| Tela | Para que serve |
|---|---|
| **Novo material** | Arrastar o material, escolher um dos **Favoritos** e gerar. Em **Opções avançadas** (fechadas por padrão, com um resumo do que está valendo) ficam o modelo de IA, o formato (série ou vídeo único), a quantidade de vídeos, a voz, a personalidade, a velocidade da fala, o gameplay, a música e as instruções livres para o roteiro. **Idioma e sotaque**: português do Brasil ou de Portugal, espanhol (América Latina ou Espanha), inglês (EUA ou Reino Unido), francês ou italiano; muda o roteiro, as legendas, o quiz e as vozes. **Quem fala**: um narrador ou **diálogo** (professor que explica e aluno confuso que pergunta, cada um com sua voz e cor de legenda). **Uso do PC enquanto gera**: Leve (dá para usar o PC normalmente, mais lento), Equilibrado (padrão) ou Máximo (mais rápido, o PC fica pesado); o DoomResume roda com prioridade menor, deixa núcleos livres e libera a placa de vídeo antes de carregar cada modelo. **Quiz no fim do vídeo**: pergunta com 3 opções, contagem 3-2-1 e a resposta. O material pode ser PDF, Word, **PowerPoint** (com as anotações), TXT/MD, **fotos do caderno** (arraste várias: viram um material só, lido pela IA de visão) ou o **link de uma página** (Wikipédia, artigo...). |
| **Roteiros** | Aba **Texto**: escolher entre **3 títulos e 3 ganchos** de abertura sugeridos, editar as falas, trocar quem fala (PROF/ALUNO) no diálogo, editar o quiz, **Conferir com o material** (marca em amarelo palavras e números que não aparecem no material, para achar o que a IA inventou), mudar a ordem (arrastando ou com Alt + setas) e ouvir uma fala. Aba **Imagens**: escolher a imagem de cada fala (as imagens e gráficos do próprio PDF, PowerPoint ou Word aparecem como `fig1`, `fig2`... e já entram no vídeo sozinhas), com miniatura, aviso de imagem faltando, sugestões e envio na hora. Tudo é salvo sozinho, e só o que mudou é narrado de novo. |
| **Gerando** | Etapas, tempo e registro ao vivo, com botão de parar. Se o DoomResume fechar no meio (ou o PC desligar), na próxima vez aparece **Continuar de onde parou**: o que já estava pronto é aproveitado. Os erros aparecem explicados, com o que fazer. Embaixo, a **fila** (tirar um item, **Pausar a fila** para liberar o PC depois do atual, ou **Parar tudo**) e os trabalhos terminados, com atalho para ver o resultado. |
| **Vídeos** | Assistir no formato de celular, trocar o gameplay ou a voz de uma parte só e abrir a pasta. **Refazer um pedaço** narra de novo só as falas que saíram estranhas (com a mesma voz). **Postar…** mostra a legenda do post com hashtags (editável, fica salva) e exporta vídeo, legenda e capa para `saida\<material>\postar\`. |
| **Personalidades** | Perfis prontos (tsundere, vovô rabugento...) e os seus, montados com traços, emoção, intensidade, ritmo, gírias, humor e bordão. A personalidade muda o jeito de escrever e de falar, nunca o conteúdo. |
| **Vozes** | Mostra as vozes do idioma escolhido em Novo material (cada idioma tem as suas, com o sotaque de lá). Preparar o motor de vozes, ouvir o banco de vozes, criar ou atualizar **só as vozes que você escolher** (ou uma só, pelo botão da própria voz), criar uma voz pela descrição ou clonar de uma gravação de 10 a 30 s (só de quem autorizou). |
| **Recentes** (barra lateral) | Passe o mouse e clique no **×** para **tirar da lista** (os arquivos ficam) ou **apagar de vez** o material e os vídeos. Mandar o mesmo material de novo o traz de volta. |
| **Biblioteca** | Abas **Gameplay** (miniatura, prévia ao passar o mouse, duração), **Músicas** (ouvir) e **Imagens**. Adicione arquivos pelo botão ou arrastando para a janela, apague, ou desligue a chavinha para um gameplay ou música sair do sorteio sem apagar. |

No pé da barra lateral ficam o **Verificar o PC** (Ollama, modelo, placa de vídeo, FFmpeg, vozes, gameplay, música e imagens, cada um com o botão que resolve), a **Pasta de saída**, a luz do Ollama e a versão, com **Procurar atualizações**.

## Favoritos e estilos de roteiro

- **Estilo do roteiro** é o jeito de contar. Vêm três prontos: 🧠 Brainrot, 💅 Fofoca e 🧪 Professor maluco. Você pode editar os de fábrica (e voltar ao original) ou criar os seus.
- **Favorito** é uma combinação pronta de estilo, personalidade, voz e velocidade, com nome e emoji. São 3 espaços no fim da tela Novo material, e um clique aplica tudo.

Seus estilos ficam em `recursos\estilos\` e os favoritos em `recursos\favoritos.json`.

## A pasta do programa

```
DoomResume\
├── DoomResume.exe       abre o programa
├── README.md            este arquivo
├── saida\               os vídeos prontos (uma pasta por material)
└── recursos\
    ├── gameplay\        seus vídeos de fundo
    ├── musica\          músicas de fundo
    ├── imagens\         memes; o nome do arquivo é a palavra-chave (chocado.png, chocado_2.png...)
    ├── vozes\           banco de vozes (cada voz é uma pasta com referencia.wav)
    ├── personalidades\  personalidades que você criou
    ├── estilos\         estilos de roteiro que você criou ou editou
    ├── modelos\         as IAs baixadas (vários GB, baixam uma vez só)
    ├── config.yaml      as suas configurações
    ├── docs\            guia de instalação
    └── app\             o código do programa
```

O que é seu (vídeos, vozes, gameplay, modelos, estilos, favoritos, `biblioteca.json` e `config.yaml`) fica fora do git. As atualizações nunca apagam isso nem baixam de novo.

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

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| Luz do Ollama vermelha ou "Ollama não respondeu" | Abra o app do Ollama (ou rode `ollama serve`). |
| O `DoomResume.exe` avisa que fechou com erro | O motivo está no fim de `recursos\interface.log`. Para ver ao vivo, rode `python recursos\app\interface.py`. |
| O `.exe` não acha o Python | Aceite o instalador que ele oferece. Ou escreva o caminho do `pythonw.exe` na primeira linha de `recursos\python.txt` (veja com `where pythonw`). |
| Demora muito para gerar | A primeira vez com uma voz nova cria a voz e baixa os modelos (só uma vez). Depois disso, veja os horários na tela Gerando. Se a narração estiver lenta, o **Verificar o PC** mostra se a voz roda na placa de vídeo. Numa placa com pouca memória, use o perfil de 6 ou 8 GB. |
| Uma imagem do PDF não devia aparecer | Na aba **Imagens** do roteiro, apague o `fig` daquela fala. Para desligar todas: `imagens: do_material: false` no `recursos\config.yaml`. |
| A voz saiu robótica | O motor de vozes ainda não está pronto e ele usou a voz reserva (Kokoro). Termine os passos da página Vozes. |
| A voz saiu com sotaque de Portugal | Vozes criadas antes da 0.7.1 aparecem com a etiqueta **SOTAQUE ANTIGO** na página Vozes. Clique em **Atualizar esta voz** na voz que você usa, ou em **Criar ou atualizar** no topo para escolher quais. Se ainda puxar para Portugal, clone uma gravação sua de 20 s falando com o seu sotaque. |
| Saíram vídeos demais para um material pequeno | No automático é no máximo 1 vídeo a cada 5 mil caracteres (`roteiro.caracteres_por_video` no `config.yaml`). Para um número fixo, escolha a quantidade nas Opções avançadas. |
| Fotos do caderno não são lidas | Elas usam o mesmo Gemma 4 12B dos roteiros (`ollama pull gemma4:12b`; o Verificar o PC avisa). Para usar outro, mude `roteiro.modelo_visao` no `config.yaml`. |
| O roteiro falou algo que não está no material | Em Roteiros, clique em **Conferir com o material** e corrija as falas marcadas. É uma checagem por palavras: comparações e piadas também aparecem, confira com calma. |
| Só funciona abrindo como Administrador | Alguma pasta foi criada rodando como Administrador. Clique em **Verificar o PC > Consertar** (o Windows pede confirmação uma vez) e abra normalmente daí em diante. |
| Vozes em outro idioma saem com sotaque errado | Cada idioma tem as próprias vozes: na página Vozes (com o idioma escolhido em Novo material) clique em **Criar ou atualizar**. Até lá o vídeo usa a voz reserva do Kokoro daquele idioma. |
| A instalação do motor de vozes falhou | O motivo está em `recursos\instalacao.log`. |
| Legendas sem a fonte Anton | O FFmpeg precisa ter libass. A versão do `winget install Gyan.FFmpeg` tem. |
| Quero relatar um erro | **Relatar um problema** (barra lateral) junta registros, configurações e o Verificar o PC num `.zip` em `saida\_relatorios`, sem vídeos nem vozes e com o seu usuário do Windows escondido. Mande o arquivo pelo GitHub (Issues). |
| Não sei se está tudo funcionando | **Verificar o PC > Teste completo** testa de verdade cada peça (IA, fotos, voz, legendas, vídeo) e grava o resumo em `recursos\autoteste.log`. O roteiro de testes manuais está em [recursos/docs/TESTES_FINAIS.md](recursos/docs/TESTES_FINAIS.md). |
| Erro de memória da placa de vídeo | Feche jogos e navegadores com vídeo, ou escolha um perfil de placa menor nas Opções avançadas. |
| PDF escaneado (só imagem) | Passe ele por um OCR antes, por exemplo o `ocrmypdf`. |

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

## Para quem mexe no código

### Como um vídeo é feito

| Etapa | Ferramenta local | Fica salvo em `saida\<material>\` |
|---|---|---|
| 1. Ler o material e tirar as imagens | PyMuPDF | `texto.txt`, `figuras\fig1.png`... |
| 2. Resumir em tópicos (pulado se o material tiver menos de 6 mil caracteres) | Ollama + Gemma 4 12B | `topicos.json` |
| 3. Planejar a série cobrindo tudo | Ollama + Gemma 4 12B | `plano.json` |
| 4. Escrever os roteiros | Ollama + Gemma 4 12B | `roteiros\ep01.json`... |
| 5. Narrar, várias falas de uma vez | Qwen3-TTS 1.7B (Kokoro de reserva) | `ep01\narracao.wav` |
| 6. Sincronizar as legendas | faster-whisper large-v3-turbo | `ep01\palavras.json`, `legendas.ass` |
| 7. Montar em 1080x1920 | FFmpeg (NVENC) | `videos\01 - Titulo.mp4` |

Cada etapa é pulada se o resultado já existir, então editar um roteiro refaz só a narração e a montagem dele. O modelo de texto sai da placa de vídeo antes da narração, e assim tudo cabe em 12 GB.

### Código

```
recursos\app\
├── interface.py · gerar.py · criar_vozes.py · perfis.py   pontos de entrada
├── config_padrao.yaml
├── doomresume\
│   ├── config.py          caminhos (APP, RECURSOS, RAIZ) e leitura do config
│   ├── inicio.py          prepara o ambiente e move pastas do formato antigo
│   ├── atualizacao.py     procura e instala versões publicadas (tags vX.Y.Z)
│   ├── instalacao.py      instala o motor de vozes e bibliotecas sem trocar o torch com CUDA
│   ├── leitura.py         extrai o texto (PDF, Word, PowerPoint, fotos via IA de visão, páginas web)
│   ├── checagem.py        confere as falas contra o material (palavras inventadas)
│   ├── idiomas.py         idiomas e sotaques: roteiro, Whisper, quiz, vozes e Kokoro de cada um
│   ├── erros.py           erros técnicos viram mensagens claras; permissões das pastas
│   ├── desempenho.py      prioridade, núcleos, VRAM e perfis de placa (3 a 24 GB)
│   ├── autoteste.py       Teste completo do PC (Verificar o PC > Teste completo)
│   ├── relatorio.py       Relatar um problema: registros e versões num .zip
│   ├── roteirista.py      resumo → plano da série → roteiros
│   ├── favoritos.py       estilos de roteiro e os 3 favoritos
│   ├── biblioteca.py      gameplay, músicas e imagens: ligados/desligados, miniaturas, duração
│   ├── postagem.py        legenda do post com hashtags e exportação para postar
│   ├── avisos.py          aviso do Windows quando um trabalho termina
│   ├── personalidades.py  traços, emoções e perfis do narrador
│   ├── vozes.py           banco de vozes
│   ├── tts\               motores de voz: qwen, kokoro, piper, espeak (teste)
│   ├── alinhamento.py     tempo de cada palavra
│   ├── legendas.py        legendas .ass animadas
│   ├── visuals\           fundo de gameplay
│   ├── montagem.py        FFmpeg
│   ├── pipeline.py        junta tudo, com cache por etapa
│   └── gui\               servidor local (FastAPI) + telas (HTML/CSS/JS) na janela pywebview
├── prompts\               prompts do roteiro, estilos de fábrica e catálogo de personalidades
├── fontes\                fonte Anton das legendas
├── lancador\              código do DoomResume.exe (C), ícone e scripts para compilar
├── instalador\            instalar.ps1 (instala o que falta) e setup.nsi + gerar_setup.sh (DoomResume-Setup.exe)
└── tests\
```

### Testes

Os testes não precisam de placa de vídeo, mas precisam do FFmpeg e do espeak-ng instalados:

```
python recursos\app\tests\teste_ponta_a_ponta.py   # pipeline inteiro com um Ollama falso
python recursos\app\tests\teste_interface.py       # servidor e telas
python recursos\app\tests\teste_vozes_perfis.py    # banco de vozes e personalidades
python recursos\app\tests\teste_instalacao.py      # instalador do motor de vozes
python recursos\app\tests\teste_organizacao.py     # pastas, config e atualização
python recursos\app\tests\teste_revisao.py         # correções da revisão 0.3.1
python recursos\app\tests\teste_etapa2.py          # favoritos, Roteiros, Verificar o PC, Biblioteca, fila, refazer fala, postar
python recursos\app\tests\teste_sotaque_episodios.py # sotaque brasileiro e número de vídeos no automático
python recursos\app\tests\teste_etapa3.py          # diálogo, quiz, ganchos/títulos, checagem, PowerPoint, fotos, link, vozes escolhidas
python recursos\app\tests\teste_09.py              # idioma, erros claros, retomar interrompidos, Recentes, permissões
python recursos\app\tests\teste_10.py              # teste decisivo: fila PDF + PowerPoint + fotos, fecha no meio e continua
python recursos\app\tests\teste_placas.py          # perfis de placa de 3 a 24 GB e personalizado
python recursos\app\tests\teste_autoteste.py       # o Teste completo do Verificar o PC
python recursos\app\tests\teste_lancamento.py      # Relatar um problema e aviso de responsabilidade
python recursos\app\tests\teste_figuras.py         # imagens e gráficos do PDF/PowerPoint no vídeo
python recursos\app\tests\teste_velocidade.py      # voz em lote e material curto sem resumo
```

No PC de verdade, rode **Verificar o PC > Teste completo** e siga [recursos/docs/TESTES_FINAIS.md](recursos/docs/TESTES_FINAIS.md) antes de lançar.

### Publicar uma versão

É a release publicada que faz o botão Atualizar aparecer nos PCs.

1. Troque `__version__` em `recursos\app\doomresume\__init__.py` e junte no main.
2. No GitHub, crie a release com a tag `vX.Y.Z` apontando para esse commit, com as novidades nas notas.
3. O GitHub gera o `DoomResume-Setup-X.Y.Z.exe` sozinho e anexa na release (`.github/workflows/instalador.yml`, uns 2 minutos). Para gerar no Linux: `sh recursos/app/instalador/gerar_setup.sh` (precisa do `nsis`).
4. Se mudar telas, refaça o tutorial: `node recursos/docs/tutorial/gerar_pdf.js` (o texto está em `recursos/docs/tutorial/tutorial.html`).

## Licença e créditos

Criado por **Caio** · [github.com/Saintcarmo1](https://github.com/Saintcarmo1)

O DoomResume é livre: pode usar, copiar, modificar e compartilhar, desde que mantenha o crédito ao autor ([licença MIT](LICENSE)). O crédito também aparece no pé da barra lateral do programa e no instalador.

**Aviso de responsabilidade:** o DoomResume é só uma ferramenta e não inclui nem fornece gameplays, músicas, imagens ou vozes de terceiros. Quem usa escolhe esses arquivos e responde sozinho por eles e pelos vídeos que publica (direitos autorais, licenças, clonagem de voz e regras das redes sociais). **Clone só a sua própria voz ou a de quem te deu permissão** (a página Vozes pede essa confirmação). O autor não se responsabiliza por usos que violem direitos de terceiros. O texto completo está no [LICENSE](LICENSE). Os modelos de IA têm as próprias licenças (Gemma: termos do Google; Qwen3-TTS: Apache 2.0; faster-whisper: MIT).

---

A fonte Anton é distribuída sob a SIL Open Font License (`recursos\app\fontes\OFL-Anton.txt`) e a Manrope também (`recursos\app\doomresume\gui\web\fontes\OFL-Manrope.txt`).
