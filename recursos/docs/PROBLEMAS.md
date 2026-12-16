# Problemas comuns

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
| Não sei se está tudo funcionando | **Verificar o PC > Teste completo** testa de verdade cada peça (IA, fotos, voz, legendas, vídeo) e grava o resumo em `recursos\autoteste.log`. O roteiro de testes manuais está em [recursos/docs/TESTES_FINAIS.md](TESTES_FINAIS.md). |
| Erro de memória da placa de vídeo | Feche jogos e navegadores com vídeo, ou escolha um perfil de placa menor nas Opções avançadas. |
| PDF escaneado (só imagem) | Passe ele por um OCR antes, por exemplo o `ocrmypdf`. |

---
[← Voltar ao README](../../README.md)
