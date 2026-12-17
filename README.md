<p align="center">
  <img src="recursos/app/lancador/icone.png" width="96" alt="">
</p>

<h1 align="center">DoomResume</h1>

<p align="center">
  Transforma material de estudo em vídeos curtos no estilo doomscrolling.<br>
  <b>Versão 1.4.0</b> · 100% local · Windows + placa NVIDIA de 3 a 24 GB
</p>

---

Você entrega um PDF, Word, PowerPoint, TXT, fotos do caderno ou o link de uma página. O DoomResume devolve uma **série de vídeos verticais de ~1 minuto** que cobre o assunto inteiro, com gameplay no fundo, voz de IA, legendas gigantes, as imagens do material e um quiz no fim.

Tudo roda no seu PC: nenhuma API paga, nenhum arquivo sai da máquina. A interface está em português e em inglês (botão **PT | EN** no topo).

## Requisitos

- Windows 10 ou 11
- Placa NVIDIA de 3 a 24 GB (o ideal é 12 GB, como a RTX 3060)
- 32 GB de memória recomendados
- Uns 30 GB livres para os modelos de IA, que são baixados uma vez só

## Instalação

1. Baixe o **`DoomResume-Setup-X.Y.Z.exe`** na última [release](https://github.com/Saintcarmo1/doomresume/releases).
2. Abra e siga as etapas: pasta, perfil da placa e o que instalar. Tudo fica na pasta escolhida, e não precisa de Administrador.
3. No fim ele abre o DoomResume.

Instalação sem o instalador e passo a passo manual: [Instalação no Windows](recursos/docs/INSTALACAO_WINDOWS.md).

## Primeiro uso

1. **Vozes:** prepare o motor de vozes (3 botões, uma vez só).
2. **Biblioteca:** adicione um ou mais vídeos de gameplay.
3. **Verificar o PC:** resolva o que estiver em vermelho.
4. **Novo material:** arraste o PDF e clique em **Escrever e revisar roteiros** (ou **⚡ Gerar rápido**).
5. **Roteiros:** revise e clique em **Gerar vídeos**. Os vídeos ficam em `saida\<material>\videos\`.

## Documentação

| | |
|---|---|
| [Tutorial em PDF](recursos/docs/Tutorial%20DoomResume.pdf) | Todas as telas, com imagens |
| [Como usar](recursos/docs/USO.md) | Telas, favoritos, fila e a pasta do programa |
| [Configurações](recursos/docs/CONFIGURACAO.md) | Placas de vídeo, `config.yaml`, atualizações e linha de comando |
| [Problemas comuns](recursos/docs/PROBLEMAS.md) | Sintoma e o que fazer |
| [Testes finais](recursos/docs/TESTES_FINAIS.md) | Roteiro para conferir tudo no PC |
| [Para quem mexe no código](recursos/docs/DESENVOLVIMENTO.md) | Como funciona, código, testes e como publicar |

Achou um erro? Use **Relatar um problema** na barra lateral e mande o `.zip` pelas [Issues](https://github.com/Saintcarmo1/doomresume/issues).

## Licença e créditos

Criado por **Caio** · [github.com/Saintcarmo1](https://github.com/Saintcarmo1)

Livre para usar, copiar, modificar e compartilhar, mantendo o crédito ao autor ([licença MIT](LICENSE)).

**Aviso de responsabilidade:** o DoomResume não inclui gameplays, músicas, imagens nem vozes de terceiros. Quem usa escolhe esses arquivos e responde por eles e pelos vídeos que publica. **Clone só a sua própria voz ou a de quem te deu permissão.** O texto completo está no [LICENSE](LICENSE). As fontes Anton e Manrope usam a SIL Open Font License, e os modelos de IA têm licenças próprias (Gemma: termos do Google; Qwen3-TTS: Apache 2.0; faster-whisper: MIT).
