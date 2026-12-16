# Instalador do DoomResume: instala o que falta (Python, Git, FFmpeg, Ollama), as bibliotecas, o
# modelo de texto e cria os atalhos com o ícone. Pode rodar de novo quando quiser: o que já está
# instalado fica como está. Não precisa de Administrador.
#
# Quem chama: o DoomResume.exe (quando não acha o Python), o botão "Instalar o que falta" do
# Verificar o PC, ou você: clique com o botão direito neste arquivo > Executar com o PowerShell.
param(
    [switch]$SemAbrir,      # não abre o DoomResume no fim
    [switch]$SemModelo      # não baixa o modelo de texto (qwen3:14b, uns 9 GB)
)
$ErrorActionPreference = "Continue"
$Host.UI.RawUI.WindowTitle = "DoomResume - instalador"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$App = Split-Path -Parent $PSScriptRoot            # recursos\app
$Recursos = Split-Path -Parent $App                # recursos
$Raiz = Split-Path -Parent $Recursos               # pasta do DoomResume.exe
$Registro = Join-Path $Recursos "instalador.log"

function Log($msg, $cor = "Gray") {
    Write-Host $msg -ForegroundColor $cor
    Add-Content -Path $Registro -Value $msg -Encoding UTF8
}
function Passo($n, $msg) { Log ""; Log "[$n/7] $msg" "Cyan" }

function AtualizarPath {
    $m = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $u = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$m;$u"
}
function Tem($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

function Winget($id, $nome) {
    Log "  Instalando $nome (pode demorar alguns minutos)..."
    winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements --scope user 2>&1 |
        ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
    if ($LASTEXITCODE -ne 0) {
        # alguns pacotes não têm instalação "só para o usuário": tenta a normal (o Windows pode pedir confirmação)
        winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements 2>&1 |
            ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
    }
    AtualizarPath
}

function AcharPython {
    foreach ($c in @("python", "py")) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -notmatch "WindowsApps") {
            $v = & $cmd.Source -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($v -match "^3\.(1[0-9])$") { return $cmd.Source }
        }
    }
    $comum = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path $comum) { return $comum }
    return $null
}

Log ""
Log "===== $(Get-Date -Format 'dd/MM/yyyy HH:mm:ss') =====" 
Log "DoomResume - instalador" "Yellow"
Log "Pasta: $Raiz"
Log "Não feche esta janela. No fim o DoomResume abre sozinho."

# 1. winget (vem com o Windows 10/11 atualizado, no "Instalador de Aplicativo")
Passo 1 "Conferindo o instalador de programas do Windows (winget)"
if (-not (Tem "winget")) {
    Log "  O winget não está neste PC. Vou abrir a Microsoft Store: instale o 'Instalador de Aplicativo' e rode este instalador de novo." "Red"
    Start-Process "ms-windows-store://pdp/?productid=9NBLGGH4NNS1"
    Read-Host "Aperte Enter para fechar"
    exit 1
}
Log "  OK"

# 2. Programas
Passo 2 "Python, Git, FFmpeg e Ollama"
$Python = AcharPython
if (-not $Python) { Winget "Python.Python.3.12" "Python 3.12"; $Python = AcharPython }
if (-not $Python) { Log "  Não consegui instalar o Python. Instale o Python 3.12 pelo site python.org e rode de novo." "Red"; Read-Host "Enter para fechar"; exit 1 }
Log "  Python: $Python"
if (-not (Tem "git")) { Winget "Git.Git" "Git (usado pelo botão Atualizar)" } else { Log "  Git: OK" }
if (-not (Tem "ffmpeg")) { Winget "Gyan.FFmpeg" "FFmpeg (monta os vídeos)" } else { Log "  FFmpeg: OK" }
if (-not (Tem "ollama")) {
    $ollamaLocal = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $ollamaLocal) { $env:Path += ";" + (Split-Path $ollamaLocal) } else { Winget "Ollama.Ollama" "Ollama (a IA que escreve os roteiros)" }
} else { Log "  Ollama: OK" }

# o pythonw.exe do Python achado: o DoomResume.exe usa o mesmo
$Pythonw = Join-Path (Split-Path $Python) "pythonw.exe"
if (Test-Path $Pythonw) { Set-Content -Path (Join-Path $Recursos "python.txt") -Value $Pythonw -Encoding UTF8 }

# 3. torch com a placa de vídeo (antes das outras bibliotecas, para o pip não pegar o que só usa a CPU)
Passo 3 "Biblioteca de IA (torch) com a placa de vídeo"
$torch = & $Python -c "import torch; print(torch.__version__)" 2>$null
if ($torch) {
    Log "  torch $torch já instalado: fica como está."
} else {
    $nvidia = [bool](Get-Command "nvidia-smi" -ErrorAction SilentlyContinue) -or (Test-Path "$env:WINDIR\System32\nvidia-smi.exe")
    if ($nvidia) {
        Log "  Placa NVIDIA encontrada: instalando o torch com CUDA (uns 3 GB)..."
        & $Python -m pip install --disable-pip-version-check torch torchaudio --index-url https://download.pytorch.org/whl/cu128 2>&1 | ForEach-Object { Log "  $_" }
    } else {
        Log "  Nenhuma placa NVIDIA: instalando o torch para o processador (fica mais devagar)..."
        & $Python -m pip install --disable-pip-version-check torch torchaudio 2>&1 | ForEach-Object { Log "  $_" }
    }
}

# 4. Bibliotecas do DoomResume (o instalador do próprio app protege o torch com CUDA)
Passo 4 "Bibliotecas do DoomResume"
Push-Location $App
& $Python -m pip install --disable-pip-version-check --upgrade pip 2>&1 | Out-Null
& $Python -c "import sys; sys.argv=['x']; from doomresume import instalacao as i; sys.exit(0 if i.instalar_requisitos() else 1)" 2>&1 | ForEach-Object { Log "  $_" }
$okPip = $LASTEXITCODE -eq 0
Pop-Location
if (-not $okPip) { Log "  Algumas bibliotecas não instalaram. O registro está em recursos\instalador.log." "Red" }

# 5. Modelo de texto
Passo 5 "Modelo de IA que escreve os roteiros"
if ($SemModelo) { Log "  Pulado." } else {
    $ollama = (Get-Command "ollama" -ErrorAction SilentlyContinue).Source
    if (-not $ollama) { $ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe" }
    if (Test-Path $ollama) {
        $modelo = & $Python -c "import sys; sys.path.insert(0, r'$App'); from doomresume.config import carregar; print(carregar().roteiro.modelo)" 2>$null
        if (-not $modelo) { $modelo = "qwen3:14b" }
        $lista = & $ollama list 2>$null
        if (-not $lista) { Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 5; $lista = & $ollama list 2>$null }
        if ($lista -match [regex]::Escape($modelo)) { Log "  $modelo já baixado." } else {
            Log "  Baixando $modelo (uns 9 GB, só na primeira vez)..."
            & $ollama pull $modelo
        }
    } else { Log "  Ollama não encontrado: abra o Ollama uma vez e rode este instalador de novo." "Red" }
}

# 6. Permissões: a pasta inteira do DoomResume gravável pelo seu usuário (sem precisar de Administrador)
Passo 6 "Permissões da pasta"
$usuario = "$env:USERDOMAIN\$env:USERNAME"
icacls "$Raiz" /grant "${usuario}:(OI)(CI)M" /T /C /Q 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Log "  Algumas pastas foram criadas como Administrador. O Windows vai pedir confirmação uma vez."
    Start-Process icacls -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "`"$Raiz`" /grant `"${usuario}:(OI)(CI)M`" /T /C /Q"
}
Log "  OK"

# 7. Atalhos com o ícone
Passo 7 "Atalhos na Área de trabalho e no Menu Iniciar"
$exe = Join-Path $Raiz "DoomResume.exe"
$icone = Join-Path $App "lancador\icone.ico"
$shell = New-Object -ComObject WScript.Shell
foreach ($pasta in @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
    $lnk = $shell.CreateShortcut((Join-Path $pasta "DoomResume.lnk"))
    $lnk.TargetPath = $exe
    $lnk.WorkingDirectory = $Raiz
    $lnk.IconLocation = "$icone,0"
    $lnk.Description = "DoomResume: vídeos de estudo estilo doomscrolling"
    $lnk.Save()
}
Log "  OK"

Log ""
Log "Pronto! O DoomResume está instalado." "Green"
Log "As vozes naturais são preparadas dentro do programa, na página Vozes."
if (-not $SemAbrir) { Start-Process $exe -WorkingDirectory $Raiz }
Start-Sleep 6
