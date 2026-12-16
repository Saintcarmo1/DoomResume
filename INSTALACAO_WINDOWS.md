# Instalação no Windows em F:\Programas\doomstudy

Tudo fica no NVMe externo (F:). A instalação (passos 1 a 7) é feita uma vez só.

## 0. Antes de começar: fixe a letra F:
Botão direito no menu Iniciar > **Gerenciamento de Disco** > botão direito no NVMe externo > **Alterar letra da unidade e caminho** > deixe como **F:**. Se a letra mudar um dia, o Python e o Ollama deixam de ser encontrados.

## 1. Python 3.12 (pelo "Python install manager")
**Já tem um Python 3.10, 3.11 ou 3.12?** (confira com `python --version`) Então pule este passo e, no passo 6, crie o ambiente com `python -m venv .venv` em vez de `py -V:3.12 -m venv .venv`. O Python base pode ficar no C: (é pequeno); tudo o que pesa vai para o `.venv` no F:.

O python.org agora distribui o **Python install manager** (`python-manager-xx.msix`). Ele mesmo fica no C: (é pequeno e não dá para mudar), mas as versões do Python que ele instala vão para a pasta que você escolher.
1. Dê dois cliques no `python-manager-xx.msix` e clique em **Instalar**.
2. Abra um PowerShell novo e diga para ele instalar os Pythons em `F:\Programas\Python`:
   ```
   New-Item -ItemType Directory -Force "$env:APPDATA\Python" | Out-Null
   '{ "install_dir": "F:\\Programas\\Python" }' | Set-Content -Encoding ascii "$env:APPDATA\Python\pymanager.json"
   ```
3. Instale o Python 3.12 (o Kokoro ainda não funciona no 3.13+):
   ```
   py install 3.12
   ```
   Se ele fizer perguntas de configuração (PATH, caminhos longos), responda `y`.
4. Confira com `py list`: o 3.12 tem que aparecer com caminho em `F:\Programas\Python`.

## 2. FFmpeg
Abra o **PowerShell** (menu Iniciar > digite PowerShell) e rode:
```
winget install Gyan.FFmpeg --location "F:\Programas\ffmpeg"
```

## 3. espeak-ng: não precisa
A voz (Kokoro) já traz a própria cópia do espeak-ng junto com os pacotes do Python, dentro do `.venv`. Não instale nada aqui.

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

## 5. Código do DoomResume
O código fica no repositório privado do GitHub. Instale o Git (`winget install Git.Git`), feche e abra o PowerShell e rode:
```
git clone https://github.com/Saintcarmo1/doomstudy F:\Programas\doomstudy
```
(O navegador pede login no GitHub na primeira vez.) Para receber atualizações depois: `cd F:\Programas\doomstudy` e `git pull`.

## 6. Ambiente do Python
**Feche e abra o PowerShell de novo** (para ele enxergar o Python e o FFmpeg) e rode, um por vez:
```
cd F:\Programas\doomstudy
py -V:3.12 -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.venv\Scripts\activate
python -m ensurepip --upgrade
python -m pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cu126
python -m pip install --no-cache-dir -r requirements.txt
```
O `Set-ExecutionPolicy` pode perguntar se você confirma: responda `S`.
Depois do `activate`, o começo da linha do PowerShell mostra `(.venv)`. Use sempre `python -m pip` (e não só `pip`): assim os pacotes vão com certeza para o `.venv` no F:.

## 6b. Voz natural (Qwen3-TTS) e banco de vozes
Com o PowerShell na pasta do projeto:
```
python -m pip install --no-cache-dir torchaudio --index-url https://download.pytorch.org/whl/cu126
python -m pip install --no-cache-dir -r requirements.txt
python criar_vozes.py
```
O último comando baixa o modelo que cria vozes (~4,5 GB, vai para `F:\Programas\doomstudy\modelos\`) e cria as 22 vozes do catálogo em `F:\Programas\doomstudy\vozes\`. Ouça os `referencia.wav` de cada pasta e escolha a sua. Na primeira narração ele baixa mais um modelo (~4,5 GB), o que clona a voz.

## 7. Confira se está tudo certo
```
python --version
ffmpeg -version
ollama list
```
Deve aparecer Python 3.12 (dentro do `.venv` ativado), a versão do FFmpeg e o `qwen3:14b` na lista.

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
