# Para quem mexe no código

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

## Código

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

## Testes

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
python recursos\app\tests\teste_idioma_ui.py       # interface em inglês (precisa do Node.js)
```

## Interface em inglês

O app é escrito em português. Com **PT | EN** em inglês, `gui/web/i18n.js` troca cada texto da tela na hora em que ele aparece, usando o dicionário `gui/web/i18n_en.js` (texto em português → inglês, com `{}` no lugar das partes que mudam). Mensagens do servidor e do registro passam pelo mesmo dicionário. Texto novo que não estiver lá aparece em português, sem quebrar nada: ao mudar uma tela, acrescente a linha no `i18n_en.js`.

No PC de verdade, rode **Verificar o PC > Teste completo** e siga [recursos/docs/TESTES_FINAIS.md](TESTES_FINAIS.md) antes de lançar.

## Publicar uma versão

É a release publicada que faz o botão Atualizar aparecer nos PCs.

1. Troque `__version__` em `recursos\app\doomresume\__init__.py` e junte no main.
2. No GitHub, crie a release com a tag `vX.Y.Z` apontando para esse commit, com as novidades nas notas.
3. O GitHub gera o `DoomResume-Setup-X.Y.Z.exe` sozinho e anexa na release (`.github/workflows/instalador.yml`, uns 2 minutos). Para gerar no Linux: `sh recursos/app/instalador/gerar_setup.sh` (precisa do `nsis`).
4. Se mudar telas, refaça o tutorial: `node recursos/docs/tutorial/gerar_pdf.js` (o texto está em `recursos/docs/tutorial/tutorial.html`).

---
[← Voltar ao README](../../README.md)
