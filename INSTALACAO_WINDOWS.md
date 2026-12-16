# Instalação no Windows em F:\Programas\doomstudy

Tudo fica no NVMe externo (F:). A instalação (passos 1 a 7) é feita uma vez só.

## 0. Antes de começar: fixe a letra F:
Botão direito no menu Iniciar > **Gerenciamento de Disco** > botão direito no NVMe externo > **Alterar letra da unidade e caminho** > deixe como **F:**. Se a letra mudar um dia, o Python e o Ollama deixam de ser encontrados.

## 1. Python 3.12
1. Baixe o instalador do Python **3.12** em https://www.python.org/downloads/windows/ (o Kokoro ainda não funciona no 3.13).
2. Na primeira tela, marque **"Add python.exe to PATH"** e clique em **"Customize installation"**.
3. Clique em **Next**. Na tela "Advanced Options", em "Customize install location", coloque:
   `F:\Programas\Python312`
4. Clique em **Install**.

## 2. FFmpeg
Abra o **PowerShell** (menu Iniciar > digite PowerShell) e rode:
```
winget install Gyan.FFmpeg --location "F:\Programas\ffmpeg"
```

## 3. espeak-ng (pronúncia em português da voz)
Baixe o arquivo `.msi` mais recente em https://github.com/espeak-ng/espeak-ng/releases e, quando o instalador perguntar a pasta, escolha:
`F:\Programas\eSpeak NG`

## 4. Ollama (o modelo que escreve os roteiros)
1. No PowerShell, diga para o Ollama guardar os modelos no F:
   ```
   setx OLLAMA_MODELS "F:\Programas\Ollama\models"
   ```
2. **Feche o PowerShell** e baixe o `OllamaSetup.exe` em https://ollama.com/download/windows
3. Abra um **PowerShell novo**, entre na pasta onde o instalador foi baixado e instale no F:
   ```
   cd $HOME\Downloads
   .\OllamaSetup.exe /DIR="F:\Programas\Ollama"
   ```
4. Baixe o modelo (uns 9 GB, vai para `F:\Programas\Ollama\models`):
   ```
   ollama pull qwen3:14b
   ```

## 5. Código do DoomStudy
1. Baixe o `doomstudy.zip`.
2. Botão direito > **Extrair tudo...** > no campo de destino coloque **`F:\Programas`** (só isso, o zip já tem a pasta `doomstudy` dentro).
3. Confira: o arquivo `F:\Programas\doomstudy\gerar.py` tem que existir. Se ficou `F:\Programas\doomstudy\doomstudy\gerar.py`, mova a pasta de dentro para `F:\Programas`.

## 6. Ambiente do Python
**Feche e abra o PowerShell de novo** (para ele enxergar o Python e o FFmpeg) e rode, um por vez:
```
cd F:\Programas\doomstudy
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.venv\Scripts\activate
pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cu126
pip install --no-cache-dir -r requirements.txt
```
O `Set-ExecutionPolicy` pode perguntar se você confirma: responda `S`.
Depois do `activate`, o começo da linha do PowerShell mostra `(.venv)`.

## 7. Confira se está tudo certo
```
python --version
ffmpeg -version
ollama list
```
Deve aparecer Python 3.12, a versão do FFmpeg e o `qwen3:14b` na lista.

## 8. Coloque o gameplay
Copie os vídeos `.mp4` de gameplay para:
`F:\Programas\doomstudy\assets\gameplay\`
Horizontal funciona (o programa corta o meio). O ideal é 5 a 30 minutos por vídeo. Se tiver vários, ele sorteia.

Opcional: músicas em `F:\Programas\doomstudy\assets\musica\` e memes em `F:\Programas\doomstudy\assets\imagens\` (o nome do arquivo é a palavra-chave, ex. `chocado.png`).

## 9. Gere os vídeos
Coloque o PDF em `F:\Programas\doomstudy` e rode:
```
python gerar.py apostila.pdf
```
Se o nome tiver espaços, use aspas: `python gerar.py "Resumo de Bio.pdf"`.

Os vídeos ficam em `F:\Programas\doomstudy\saida\<nome do pdf>\videos\`.
A primeira vez demora mais porque baixa a voz e o Whisper (uns 800 MB, para `F:\Programas\doomstudy\modelos\`).

## Das próximas vezes
Abra o PowerShell e rode:
```
cd F:\Programas\doomstudy
.venv\Scripts\activate
python gerar.py outro.pdf
```
