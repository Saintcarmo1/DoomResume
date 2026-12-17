# Como usar o DoomResume

O passo a passo com imagens está no [tutorial em PDF](Tutorial%20DoomResume.pdf).

## Primeiro uso, em detalhes

1. **Abra o `DoomResume.exe`.** Dica: clique nele com o botão direito e escolha **Enviar para > Área de trabalho** para criar um atalho.
2. **Prepare as vozes** na página **Vozes**. Isso é feito uma vez só, em três passos com botão: instalar o motor de vozes, baixar os modelos (uns 9 GB) e criar as 22 vozes do catálogo. Ouça as vozes e escolha a sua.
3. **Coloque gameplay** na página **Biblioteca** (botão **+ Adicionar** ou arrastando para a janela): um ou mais vídeos de 5 a 30 minutos, de qualquer jogo. Vídeo horizontal também serve, porque o programa corta o meio. Músicas e memes são opcionais e entram pelas abas da mesma página.
4. Clique em **Verificar o PC**, no pé da barra lateral, e resolva o que estiver em vermelho. Ele abre sozinho na primeira vez e sempre que falta algo.
5. Em **Novo material**, arraste o PDF, escolha um favorito (ou abra **Opções avançadas**) e clique em **Escrever e revisar roteiros**.
6. Em **Roteiros**, revise o texto e as imagens e clique em **Gerar vídeos**.
7. Assista em **Vídeos**. Os arquivos ficam em `saida\<nome do material>\videos\`.

**Interface em inglês:** use o botão **PT | EN** no canto de cima, ao lado do modo claro/escuro. Ele troca só os textos do programa; o idioma dos vídeos continua em **Opções avançadas > Idioma e sotaque**. Na primeira vez o DoomResume segue o idioma do Windows.

Para gerar sem revisar, use **⚡ Gerar rápido** na tela Novo material. Na primeira vez um **tutorial rápido** mostra cada parte da tela; ele fica no pé da barra lateral para ver de novo.

**Vários materiais de uma vez:** arraste vários arquivos (ou escolha vários) na tela Novo material. Cada um entra na fila com as opções da tela e é gerado um depois do outro. Qualquer pedido feito enquanto algo está rodando também entra na fila. Quando cada um termina, aparece um aviso do Windows (dá para desligar com `avisos: notificacao: false` no `config.yaml`).

> Uma apostila de uns 35 mil caracteres leva cerca de 10 minutos para virar roteiro com o Gemma 4 12B. A narração e a montagem levam segundos por vídeo.

## As telas

### Novo material
- Arraste o material: PDF, Word, PowerPoint (com as anotações), TXT/MD, várias **fotos do caderno** (viram um material só) ou o **link de uma página**.
- Escolha um dos **Favoritos** e gere.
- **Opções avançadas** (fechadas por padrão, com um resumo do que está valendo):
  - modelo de IA, série ou vídeo único, quantidade de vídeos;
  - voz, personalidade, velocidade da fala, gameplay, música e instruções livres para o roteiro;
  - **Idioma e sotaque**: português do Brasil ou de Portugal, espanhol, inglês, francês ou italiano;
  - **Quem fala**: um narrador ou **diálogo** (professor e aluno, cada um com sua voz e cor de legenda);
  - **Quiz no fim**: pergunta com 3 opções, contagem 3-2-1 e a resposta;
  - **Uso do PC enquanto gera**: Leve, Equilibrado (padrão) ou Máximo;
  - **Placa de vídeo**: o perfil de memória (veja [Configurações](CONFIGURACAO.md)).

### Roteiros
- Aba **Texto**: escolher entre 3 títulos e 3 ganchos, editar as falas e o quiz, trocar PROF/ALUNO, mudar a ordem (arrastando ou com Alt + setas) e ouvir uma fala.
- **Conferir com o material** marca em amarelo palavras e números que não estão no material.
- Aba **Imagens**: a imagem de cada fala. As imagens e gráficos do próprio material aparecem como `fig1`, `fig2`... e já entram no vídeo.
- Tudo é salvo sozinho, e só o que mudou é narrado de novo.

### Gerando
- Etapas, tempo e registro ao vivo, com botão de parar.
- Se o programa fechar no meio, na próxima vez aparece **Continuar de onde parou**.
- A **fila**: tirar um item, **Pausar a fila** ou **Parar tudo**.

### Vídeos
- Assistir no formato de celular, trocar o gameplay ou a voz de uma parte só.
- **Refazer um pedaço**: narra de novo só as falas que saíram estranhas.
- **Postar…**: legenda do post com hashtags e exportação de vídeo, legenda e capa para `saida\<material>\postar\`.

### Personalidades
- Perfis prontos (tsundere, vovô rabugento...) e os seus. Mudam o jeito de escrever e de falar, nunca o conteúdo.

### Vozes
- Preparar o motor de vozes, ouvir e criar ou atualizar as vozes do idioma escolhido.
- Criar uma voz pela descrição, ou clonar de uma gravação de 10 a 30 s (só a sua voz ou com permissão).

### Biblioteca
- Abas **Gameplay**, **Músicas** e **Imagens**. Adicione pelo botão ou arrastando, apague, ou desligue a chavinha para tirar do sorteio sem apagar.

### Barra lateral
- **Recentes**: o **×** tira da lista ou apaga o material e os vídeos.
- **Verificar o PC** (com o **Teste completo**), **Pasta de saída**, **Relatar um problema**, **Tutorial rápido** e **Procurar atualizações**.

## Favoritos e estilos de roteiro

- **Estilo do roteiro** é o jeito de contar. Vêm três prontos: 🧠 Brainrot, 💅 Fofoca e 🧪 Professor maluco. Você pode editar os de fábrica (e voltar ao original) ou criar os seus.
- **Favorito** é uma combinação pronta de estilo, personalidade, voz e velocidade, com nome e emoji. São 3 espaços no fim da tela Novo material, e um clique aplica tudo.

Seus estilos ficam em `recursos\estilos\` e os favoritos em `recursos\favoritos.json`.

## A pasta do programa

```
DoomResume\
├── DoomResume.exe       abre o programa
├── README.md            apresentação e links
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
    ├── docs\            tutorial e guias
    └── app\             o código do programa
```

O que é seu (vídeos, vozes, gameplay, modelos, estilos, favoritos, `biblioteca.json` e `config.yaml`) fica fora do git. As atualizações nunca apagam isso nem baixam de novo.

---
[← Voltar ao README](../../README.md)
