# Testes finais do DoomResume

Use esta lista antes de lançar uma versão. Ela tem duas camadas:

1. **Teste completo automático:** confere cada peça de verdade no seu PC (uns 5 a 15 minutos).
2. **Roteiro manual:** o que só uma pessoa consegue julgar, como a qualidade da voz, se a tela está clara e se o vídeo ficou bom.

Marque `[x]` em cada item que passar. Quando algo falhar, anote o que apareceu na tela e guarde `recursos\interface.log` e `recursos\autoteste.log`.

---

## Camada 1: teste completo automático

- [ ] **Verificar o PC > Teste completo.** Ou rode no Prompt de Comando, na pasta `recursos\app`: `python -m doomresume.autoteste`.
- [ ] O teste termina e cada etapa fica **OK** (um AVISO só é aceitável se a explicação fizer sentido, por exemplo "sem placa NVIDIA"):

| Etapa | O que confere |
|---|---|
| Pastas com permissão de escrita | `recursos\` e `saida\` gravam sem modo Administrador |
| Placa de vídeo e perfil de modelos | quanta memória a placa tem e qual modelo vai ser usado |
| FFmpeg | monta vídeo, de preferência pela placa (NVENC) |
| Ollama e modelo de IA | o Ollama está ligado e o modelo do perfil responde |
| Ler PDF, Word, PowerPoint e TXT | os quatro formatos são lidos |
| Ler foto do caderno | o modelo de visão lê uma foto criada na hora |
| Voz | o Qwen3-TTS narra uma frase (ouça `recursos\autoteste\voz.wav`) |
| Legendas | o Whisper ouve essa frase de volta |
| Vídeo completo | um vídeo de diálogo com quiz, de ponta a ponta, em `saida\autoteste-doomresume\` |

- [ ] Assista ao vídeo do teste: duas vozes diferentes, legenda acompanhando a fala e o quiz no fim.
- [ ] Depois, tire o "Autoteste DoomResume" dos Recentes pelo **×**.

---

## Camada 2: roteiro manual

### A. Instalação do zero (de preferência num PC ou usuário do Windows sem nada instalado)
- [ ] Baixar o `DoomResume-Setup.exe` da página de Releases e abrir.
- [ ] O instalador sugere o perfil certo para a placa. Testar trocar para outro perfil e voltar.
- [ ] Perfil **Personalizado**: digitar outro modelo do Ollama (ex.: `qwen3.5:9b`) e a voz 0.6B. Conferir que isso foi parar em `recursos\config.yaml`.
- [ ] A instalação termina sem erro, e os atalhos aparecem na Área de Trabalho e no Menu Iniciar com o ícone do D amarelo.
- [ ] Abrir pelo atalho **sem** "Executar como administrador". O Verificar o PC não mostra erro de permissão.
- [ ] Desinstalar pelo Painel de Controle: o programa sai, e a pasta `saida\` com os vídeos continua lá.

### B. Primeira abertura
- [ ] O Verificar o PC abre sozinho e, depois de fechado, o Tutorial rápido mostra os 8 passos.
- [ ] Página **Vozes > Prepare as vozes naturais**: instalar, baixar modelos e criar as vozes. O andamento aparece em Gerando.
- [ ] Tocar a amostra de 3 vozes: **sotaque brasileiro**, sem chiado e sem cortar o fim.
- [ ] Recriar **só uma** voz pelo diálogo de escolha (as outras não mudam).

### C. Tipos de material (com Diálogo e Quiz ligados)
- [ ] PDF grande (o `lab5.pdf` ou uma apostila de 30+ páginas).
- [ ] PowerPoint com anotações do apresentador.
- [ ] Word.
- [ ] 2 ou 3 fotos do caderno juntas, que viram um material só.
- [ ] Link de uma página da Wikipédia.
- [ ] TXT curto: deve virar **1 vídeo**, não vários.
- [ ] PDF curto com imagens (ex.: o da Montanha-Russa): a tela Gerando diz "Material curto: indo direto para o plano" e "N imagem(ns) do material vão aparecer no vídeo".
- [ ] **Tempo:** com uma voz que já existe, anote os horários da tela Gerando. Um PDF de 3 páginas deve ficar bem abaixo dos 20 min da 1.1. Mande o print se alguma etapa passar de 3 min.

### D. Fila, pausa e retomada (o teste decisivo)
- [ ] Arrastar PDF + PowerPoint + fotos de uma vez: os três entram na fila.
- [ ] **Pausar a fila**: o atual termina, e o próximo só começa ao clicar de novo.
- [ ] Com algo gerando, **fechar o DoomResume** (ou matar no Gerenciador de Tarefas).
- [ ] Reabrir: aparece **Continuar / Descartar**. Clicar em Continuar: tudo termina, e o que já estava pronto não é refeito.
- [ ] Nenhum arquivo `.parcial` ou `.tmp` sobra em `saida\`.
- [ ] O aviso do Windows aparece quando cada item termina.

### E. Roteiros
- [ ] Trocar título e gancho, editar uma fala, mudar a ordem arrastando, apagar e adicionar fala.
- [ ] Trocar PROF/ALUNO de uma fala.
- [ ] ▶ de uma fala toca só ela.
- [ ] **Conferir com o material**: as marcações fazem sentido.
- [ ] Editar o quiz e marcar outra resposta certa.
- [ ] Aba **Imagens**: escolher uma imagem para uma palavra "não encontrada".
- [ ] Aba **Imagens** de um PDF com figuras: aparecem as miniaturas `fig1`, `fig2`... Apagar o `fig` de uma fala e escrever em outra: o vídeo muda junto.
- [ ] Fechar e reabrir o programa: as edições continuam lá.

### F. Vídeos
- [ ] Cada parte toca no celular de pré-visualização. Legenda grande, sincronizada, sem palavra cortada.
- [ ] Imagens aparecem quando a palavra é dita.
- [ ] As imagens e gráficos do PDF aparecem com moldura branca, legíveis em cima do gameplay, por uns 3 s.
- [ ] Música de fundo baixa, sem cobrir a voz.
- [ ] **Outro gameplay**: remonta rápido, sem narrar de novo.
- [ ] **Trocar voz**: narra de novo com a voz nova.
- [ ] **Refazer um pedaço**: só a fala marcada muda, e com a mesma voz.
- [ ] **Postar… > Exportar todas as partes**: a pasta `postar\` tem vídeo, legenda e capa de cada parte.
- [ ] Abrir um vídeo exportado no celular: toca normal (1080×1920, som ok).

### G. Opções
- [ ] **Idioma**: gerar um material curto em inglês (EUA) e em espanhol. Roteiro, legendas, quiz e vozes ficam no idioma certo.
- [ ] **Interface em inglês**: clicar em **EN** no topo, passar por todas as telas e voltar para **PT**. Nada some, e o idioma escolhido continua ao reabrir.
- [ ] **Vídeo único** em vez de série.
- [ ] **Personalidade**: criar uma, usar e ver se o roteiro e a voz mudam de jeito.
- [ ] **Favoritos**: editar um, criar um estilo próprio e usar.
- [ ] **Instruções para o roteiro**: pedir algo bem específico (ex.: "compare tudo com futebol") e conferir.
- [ ] **Uso do PC > Leve**: dá para navegar e assistir a vídeo enquanto gera.
- [ ] **Placa de vídeo**: trocar para 8 GB e 6 GB. O modelo de IA muda sozinho, e o Verificar o PC pede para baixar se faltar.

### H. Biblioteca, Recentes e atualização
- [ ] Adicionar 40+ músicas: a lista continua organizada.
- [ ] Desligar um gameplay: ele não é mais sorteado.
- [ ] **×** nos Recentes: "Tirar dos Recentes" esconde; "Apagar de vez" apaga a pasta.
- [ ] **Procurar atualizações** encontra a versão nova publicada, atualiza e reabre sem perder vídeos, vozes e configurações.

### I. Erros claros (forçar de propósito)
- [ ] Fechar o Ollama e gerar: a mensagem diz para abrir o Ollama.
- [ ] Escolher um modelo não baixado: a mensagem diz o `ollama pull` certo.
- [ ] Abrir um jogo pesado enquanto narra: aparece o aviso de memória da placa, sem travar o programa.
- [ ] Mandar um PDF escaneado (só imagem): a mensagem sugere mandar como fotos.

### J. Placas menores (se tiver como)
- [ ] Num PC com placa de 6 ou 8 GB (ou forçando o perfil): gerar um material completo sem erro de memória.
- [ ] Perfil 3–4 GB: o roteiro sai, mais simples, e a voz 0.6B narra.

---

**Pronto para lançar quando:** a camada 1 passa sem ERRO e as seções A, C, D e F passam inteiras.
