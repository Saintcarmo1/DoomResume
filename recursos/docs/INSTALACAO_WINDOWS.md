# Instalação no Windows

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

## Instalação manual, passo a passo (ex.: em F:\Programas\DoomResume)

Tudo fica no NVMe externo (F:). A instalação (passos 1 a 7) é feita uma vez só.

### 0. Antes de começar: fixe a letra F:
Botão direito no menu Iniciar > **Gerenciamento de Disco** > botão direito no NVMe externo > **Alterar letra da unidade e caminho** > deixe como **F:**. Se a letra mudar um dia, o Python e o Ollama deixam de ser encontrados.

### 1. Python 3.12 (pelo "Python install manager")
**Já tem um Python 3.10, 3.11 ou 3.12?** (confira com `python --version`) Então pule este passo.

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

### 2. FFmpeg
Abra o **PowerShell** (menu Iniciar > digite PowerShell) e rode:
```
winget install Gyan.FFmpeg --location "F:\Programas\ffmpeg"
```

### 3. espeak-ng: não precisa
A voz reserva (Kokoro) já traz a própria cópia do espeak-ng junto com os pacotes do Python. Não instale nada aqui.

### 4. Ollama (o modelo que escreve os roteiros)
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
   ollama pull gemma4:12b
   ```

### 5. Código do DoomResume
O código fica no repositório privado do GitHub. Instale o Git (`winget install Git.Git`), feche e abra o PowerShell e rode:
```
git clone https://github.com/Saintcarmo1/doomresume F:\Programas\DoomResume
```
(O navegador pede login no GitHub na primeira vez.) Depois disso, as versões novas chegam pelo botão **Atualizar** dentro do programa. (Um `git pull` na pasta também funciona, mas traz junto o que ainda está em desenvolvimento.)

### 6. Bibliotecas do Python
**Feche e abra o PowerShell de novo** (para ele enxergar o Python e o FFmpeg) e rode, um por vez:
```
cd F:\Programas\DoomResume
python -m pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cu126
python -m pip install --no-cache-dir -r recursos\app\requirements.txt
```
Use sempre `python -m pip` (e não só `pip`): assim os pacotes vão com certeza para o Python que o DoomResume usa.

### 7. Confira se está tudo certo
```
python --version
ffmpeg -version
ollama list
```
Deve aparecer Python 3.12, a versão do FFmpeg e o `gemma4:12b` na lista.

### 8. Coloque o gameplay
Copie os vídeos `.mp4` de gameplay para `F:\Programas\DoomResume\recursos\gameplay\`.
Horizontal funciona (o programa corta o meio). O ideal é 5 a 30 minutos por vídeo. Se tiver vários, ele sorteia.

Opcional: músicas em `recursos\musica\` e memes em `recursos\imagens\` (o nome do arquivo é a palavra-chave, ex. `chocado.png`).

### 9. Abra o DoomResume
Dê dois cliques em `F:\Programas\DoomResume\DoomResume.exe` (dica: botão direito > **Enviar para > Área de trabalho** cria um atalho).

1. Na página **Vozes**, siga o quadro **Prepare as vozes naturais**: se pedir, clique em **Instalar** (o DoomResume fecha, instala o motor de vozes numa janela preta e abre de novo sozinho) e depois em **Baixar e criar as vozes** (na primeira vez baixa uns 9 GB de modelos para `recursos\modelos\`). Ouça e clique em **Usar** na sua preferida.
2. Em **Novo material**, arraste o PDF, escolha as opções e gere.

Os vídeos ficam em `F:\Programas\DoomResume\saida\<nome do material>\videos\`.
A primeira geração demora mais porque baixa a voz e o Whisper (para `recursos\modelos\`).

### Se algo der errado
- O `DoomResume.exe` avisa quando a interface fecha com erro; o motivo fica no fim de `recursos\interface.log`.
- Para ver tudo ao vivo, abra pelo terminal: `cd F:\Programas\DoomResume` e `python recursos\app\interface.py`.
- Se o `.exe` não achar o Python, crie `recursos\python.txt` com o caminho do `pythonw.exe` na primeira linha (veja o caminho com `py list` ou `where pythonw`).

---
[← Voltar ao README](../../README.md)
