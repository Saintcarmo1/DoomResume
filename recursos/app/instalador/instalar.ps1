# Instalador do DoomResume: instala o que falta (Python, Git, FFmpeg, Ollama), as bibliotecas, o
# modelo de texto e cria os atalhos com o ícone. Pode rodar de novo quando quiser: o que já está
# instalado fica como está. Não precisa de Administrador.
#
# Quem chama: o DoomResume.exe (quando não acha o Python), o botão "Instalar o que falta" do
# Verificar o PC, ou você: clique com o botão direito neste arquivo > Executar com o PowerShell.
param(
    [switch]$SemAbrir,      # não abre o DoomResume no fim
    [switch]$SemModelo,     # não baixa o modelo de texto (o do perfil da placa: de 4 a 17 GB)
    [switch]$SemAtalhoArea, # não cria o atalho na Área de trabalho (o do Menu Iniciar sempre é criado)
    [string]$Placa = "",    # perfil da placa: auto, 3, 6, 8, 12, 24 ou personalizado (vazio = não mexe)
    [string]$Modelo = "",   # personalizado: modelo do Ollama
    [string]$Voz = "",      # personalizado: 1.7B ou 0.6B
    [switch]$DesignCpu,     # personalizado: criar vozes no processador
    [string]$Bundle = "",   # DoomResume-Setup: histórico git que veio junto, para o botão Atualizar
    [string]$Commit = "",   # DoomResume-Setup: versão que foi instalada
    [switch]$PythonProprio, # DoomResume-Setup: Python e bibliotecas dentro da pasta (recursos\python)
    [switch]$SemJanela      # DoomResume-Setup: roda escondido; o andamento aparece no próprio instalador
)
$ErrorActionPreference = "Continue"
$Host.UI.RawUI.WindowTitle = "DoomResume - instalador"
# escondido, o setup lê a saída no código de página do Windows; na janela azul, UTF-8
try { [Console]::OutputEncoding = $(if ($SemJanela) { [Text.Encoding]::Default } else { [Text.Encoding]::UTF8 }) } catch {}
function Pausar($msg) { if (-not $SemJanela) { Read-Host $msg | Out-Null } }

$App = Split-Path -Parent $PSScriptRoot            # recursos\app
$Recursos = Split-Path -Parent $App                # recursos
$Raiz = Split-Path -Parent $Recursos               # pasta do DoomResume.exe
$Registro = Join-Path $Recursos "instalador.log"
# Tudo o que der fica dentro da pasta do DoomResume (o disco que você escolheu), não no C:
$Programas = Join-Path $Recursos "programas"        # Git, FFmpeg e Ollama, se não tiver no PC
$PythonDir = Join-Path $Recursos "python"           # Python próprio com as bibliotecas (torch etc.)
$env:PIP_CACHE_DIR = Join-Path $Recursos "cache\pip" # downloads do pip (apagados no fim)
$env:HF_HOME = Join-Path $Recursos "modelos\huggingface"
$ProgressPreference = "SilentlyContinue"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

function Log($msg, $cor = "Gray") {
    Write-Host $msg -ForegroundColor $cor
    Add-Content -Path $Registro -Value $msg -Encoding UTF8
}
function Passo($n, $msg) { Log ""; Log "[$n/8] $msg" "Cyan" }

function AtualizarPath {
    $m = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $u = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$m;$u"
}
function Tem($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

# Não pode se chamar "Winget": o PowerShell não diferencia maiúsculas e o "winget install" daqui de dentro
# chamaria esta mesma função sem parar. Por isso o nome é outro e o winget é chamado como winget.exe.
function InstalarPrograma($id, $nome, $local = "") {
    Log "  Instalando $nome (pode demorar alguns minutos)..."
    $onde = @()
    if ($local) { $onde = @("--location", $local) }
    winget.exe install --id $id -e --silent --accept-package-agreements --accept-source-agreements --scope user @onde 2>&1 |
        ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
    if ($LASTEXITCODE -ne 0) {
        # alguns pacotes não têm instalação "só para o usuário": tenta a normal (o Windows pode pedir confirmação)
        winget.exe install --id $id -e --silent --accept-package-agreements --accept-source-agreements @onde 2>&1 |
            ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
    }
    AtualizarPath
}

function InstalarPythonProprio {
    $exe = Join-Path $PythonDir "python.exe"
    if (Test-Path $exe) { return $exe }
    Log "  Baixando o Python 3.12 para dentro da pasta do DoomResume ($PythonDir)..."
    $zip = Join-Path $env:TEMP "doomresume-python.zip"
    try {
        Invoke-WebRequest "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" -OutFile $zip -UseBasicParsing
        Expand-Archive $zip $PythonDir -Force
        Remove-Item $zip -ErrorAction SilentlyContinue
        # python312._pth: liga o site-packages e deixa o código do app (recursos\app) importável
        $pth = Get-ChildItem $PythonDir -Filter "python*._pth" | Select-Object -First 1
        Set-Content $pth.FullName -Value @("$($pth.BaseName).zip", ".", "Lib\site-packages", "..\app", "import site") -Encoding ASCII
        $gp = Join-Path $env:TEMP "doomresume-get-pip.py"
        Invoke-WebRequest "https://bootstrap.pypa.io/get-pip.py" -OutFile $gp -UseBasicParsing
        & $exe $gp --no-warn-script-location 2>&1 | ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
        Remove-Item $gp -ErrorAction SilentlyContinue
    } catch { Log "  Não consegui baixar o Python: $_" "Red" }
    if (Test-Path $exe) { return $exe }
    return $null
}

function AcharPython {
    $proprio = Join-Path $PythonDir "python.exe"
    if (Test-Path $proprio) { return $proprio }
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
if (-not (Tem "winget.exe")) {
    Log "  O winget não está neste PC. Vou abrir a Microsoft Store: instale o 'Instalador de Aplicativo' e rode este instalador de novo." "Red"
    Start-Process "ms-windows-store://pdp/?productid=9NBLGGH4NNS1"
    Pausar "Aperte Enter para fechar"
    exit 1
}
Log "  OK"

# 2. Programas
Passo 2 "Python, Git, FFmpeg e Ollama"
if ($PythonProprio) { $Python = InstalarPythonProprio } else { $Python = AcharPython }
if (-not $Python) { InstalarPrograma "Python.Python.3.12" "Python 3.12"; $Python = AcharPython }
if (-not $Python) { Log "  Não consegui instalar o Python. Instale o Python 3.12 pelo site python.org e rode de novo." "Red"; Pausar "Enter para fechar"; exit 1 }
Log "  Python: $Python"
# o que já existe no PC é usado como está; o que falta vai para recursos\programas
foreach ($d in @((Join-Path $Programas "Git\cmd"), (Join-Path $Programas "Ollama"))) { if (Test-Path $d) { $env:Path += ";$d" } }
Get-ChildItem (Join-Path $Programas "FFmpeg") -Directory -ErrorAction SilentlyContinue | ForEach-Object { $env:Path += ";" + (Join-Path $_.FullName "bin") }
if (-not (Tem "git")) { InstalarPrograma "Git.Git" "Git (usado pelo botão Atualizar)" (Join-Path $Programas "Git") } else { Log "  Git: OK" }
if (-not (Tem "ffmpeg")) { InstalarPrograma "Gyan.FFmpeg" "FFmpeg (monta os vídeos)" (Join-Path $Programas "FFmpeg") } else { Log "  FFmpeg: OK" }
if (-not (Tem "ollama")) {
    $ollamaLocal = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $ollamaLocal) { $env:Path += ";" + (Split-Path $ollamaLocal) } else { InstalarPrograma "Ollama.Ollama" "Ollama (a IA que escreve os roteiros)" (Join-Path $Programas "Ollama") }
} else { Log "  Ollama: OK" }

# Modelos do Ollama (de 4 a 17 GB) na pasta do DoomResume. Se o Ollama já tem modelos em outro lugar
# (ou você escolheu a pasta nas configurações dele), fica como está para não baixar tudo de novo.
$ollama = (Get-Command "ollama" -ErrorAction SilentlyContinue).Source
$modelosOllama = Join-Path $Recursos "modelos\ollama"
$jaDefinido = [Environment]::GetEnvironmentVariable("OLLAMA_MODELS", "User")
if ($jaDefinido) {
    $env:OLLAMA_MODELS = $jaDefinido
    Log "  Modelos do Ollama ficam em $jaDefinido."
} elseif ($ollama) {
    $lista = & $ollama list 2>$null
    if (-not $lista) { Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 5; $lista = & $ollama list 2>$null }
    if (@($lista).Count -gt 1) {
        Log "  O Ollama já tem modelos baixados: eles continuam onde estão."
    } else {
        [Environment]::SetEnvironmentVariable("OLLAMA_MODELS", $modelosOllama, "User")
        $env:OLLAMA_MODELS = $modelosOllama
        Get-Process "ollama app", "ollama" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep 2
        Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep 4
        Log "  Modelos do Ollama vão para $modelosOllama."
    }
}

# o pythonw.exe do Python achado: o DoomResume.exe usa o mesmo
$Pythonw = Join-Path (Split-Path $Python) "pythonw.exe"
if (Test-Path $Pythonw) { Set-Content -Path (Join-Path $Recursos "python.txt") -Value $Pythonw -Encoding UTF8 }

# 3. Código ligado ao GitHub (o botão Atualizar usa o git)
Passo 3 "Ligando o DoomResume às atualizações"
if ($Bundle -and (Test-Path $Bundle) -and (Tem "git")) {
    Push-Location $Raiz
    if (-not (Test-Path (Join-Path $Raiz ".git"))) {
        git init -q -b main 2>&1 | Out-Null
        git remote add origin "https://github.com/Saintcarmo1/doomresume.git" 2>&1 | Out-Null
    }
    git fetch -q $Bundle "+HEAD:refs/remotes/origin/main" "+refs/tags/*:refs/tags/*" 2>&1 |
        ForEach-Object { Add-Content -Path $Registro -Value $_ -Encoding UTF8 }
    if ($Commit) { git reset -q $Commit 2>&1 | Out-Null } else { git reset -q origin/main 2>&1 | Out-Null }
    git branch -q --set-upstream-to=origin/main main 2>&1 | Out-Null
    # a pasta .github só serve no site do GitHub: fica fora da pasta do programa, também nas atualizações
    git sparse-checkout set --no-cone "/*" "!/.github/" 2>&1 | Out-Null
    Pop-Location
    Remove-Item $Bundle -ErrorAction SilentlyContinue
    Log "  OK"
} elseif (Test-Path (Join-Path $Raiz ".git")) { Log "  Já ligado (clone git)." } else { Log "  Pulado." }

# 4. torch com a placa de vídeo (antes das outras bibliotecas, para o pip não pegar o que só usa a CPU)
Passo 4 "Biblioteca de IA (torch) com a placa de vídeo"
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

# 5. Bibliotecas do DoomResume (o instalador do próprio app protege o torch com CUDA)
Passo 5 "Bibliotecas do DoomResume"
Push-Location $App
& $Python -m pip install --disable-pip-version-check --upgrade pip 2>&1 | Out-Null
& $Python -c "import sys; sys.argv=['x']; from doomresume import instalacao as i; sys.exit(0 if i.instalar_requisitos() else 1)" 2>&1 | ForEach-Object { Log "  $_" }
$okPip = $LASTEXITCODE -eq 0
Pop-Location
if (-not $okPip) { Log "  Algumas bibliotecas não instalaram. O registro está em recursos\instalador.log." "Red" }

# 6. Perfil da placa de vídeo e modelo de texto
Passo 6 "Perfil da placa de vídeo e modelo de IA"
if ($Placa) {
    $args_ = @("-m", "doomresume.desempenho", "--placa", $Placa)
    if ($Modelo) { $args_ += @("--modelo", $Modelo) }
    if ($Voz) { $args_ += @("--voz", $Voz) }
    if ($DesignCpu) { $args_ += "--design-cpu" }
    Push-Location $App
    $perfil = & $Python @args_ 2>&1
    Pop-Location
    Log "  $perfil"
}
if ($SemModelo) { Log "  Pulado." } else {
    $ollama = (Get-Command "ollama" -ErrorAction SilentlyContinue).Source
    if (-not $ollama) { $ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe" }
    if (Test-Path $ollama) {
        $modelo = & $Python -c "import sys; sys.path.insert(0, r'$App'); from doomresume.config import carregar; print(carregar().roteiro.modelo)" 2>$null
        if (-not $modelo) { $modelo = "gemma4:12b" }
        $lista = & $ollama list 2>$null
        if (-not $lista) { Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 5; $lista = & $ollama list 2>$null }
        if ($lista -match [regex]::Escape($modelo)) { Log "  $modelo já baixado." } else {
            Log "  Baixando $modelo (de 4 a 17 GB, conforme o perfil; só na primeira vez)..."
            & $ollama pull $modelo
        }
    } else { Log "  Ollama não encontrado: abra o Ollama uma vez e rode este instalador de novo." "Red" }
}

# 7. Permissões: a pasta inteira do DoomResume gravável pelo seu usuário (sem precisar de Administrador)
Passo 7 "Permissões da pasta"
$usuario = "$env:USERDOMAIN\$env:USERNAME"
icacls "$Raiz" /grant "${usuario}:(OI)(CI)M" /T /C /Q 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Log "  Algumas pastas foram criadas como Administrador. O Windows vai pedir confirmação uma vez."
    Start-Process icacls -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "`"$Raiz`" /grant `"${usuario}:(OI)(CI)M`" /T /C /Q"
}
Log "  OK"

# 8. Atalhos com o ícone
Passo 8 "Atalhos na Área de trabalho e no Menu Iniciar"
$exe = Join-Path $Raiz "DoomResume.exe"
$icone = Join-Path $App "lancador\icone.ico"
$shell = New-Object -ComObject WScript.Shell
$pastas = @((Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))
if (-not $SemAtalhoArea) { $pastas += [Environment]::GetFolderPath("Desktop") }
foreach ($pasta in $pastas) {
    $lnk = $shell.CreateShortcut((Join-Path $pasta "DoomResume.lnk"))
    $lnk.TargetPath = $exe
    $lnk.WorkingDirectory = $Raiz
    $lnk.IconLocation = "$icone,0"
    $lnk.Description = "DoomResume: vídeos de estudo estilo doomscrolling"
    $lnk.Save()
}
Log "  OK"

Remove-Item $env:PIP_CACHE_DIR -Recurse -Force -ErrorAction SilentlyContinue  # uns 3 GB de downloads
Log ""
if (-not $okPip) {
    # sem as bibliotecas o programa não abre: avisa em vez de dizer "Pronto!" (o setup mostra o aviso)
    Log "A instalação ficou incompleta: as bibliotecas do passo 5 não instalaram." "Red"
    Log "Rode o instalador de novo na mesma pasta (o que já foi feito é pulado) ou mande o recursos\instalador.log." "Red"
    if (-not $SemJanela) { Start-Sleep 6 }
    exit 2
}
Log "Pronto! O DoomResume está instalado." "Green"
Log "As vozes naturais são preparadas dentro do programa, na página Vozes."
if (-not $SemAbrir) { Start-Process $exe -WorkingDirectory $Raiz }
if (-not $SemJanela) { Start-Sleep 6 }
