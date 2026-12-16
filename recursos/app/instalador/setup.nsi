; Instalador do DoomResume (DoomResume-Setup.exe), feito com o NSIS.
; Gerar: sh recursos/app/instalador/gerar_setup.sh   (precisa do makensis: apt install nsis)
; Na página de Releases ele é gerado sozinho pelo GitHub (.github/workflows/instalador.yml).
;
; Etapas: boas-vindas > pasta > placa de vídeo (perfil) > modelo personalizado (só se escolher) >
; o que instalar > instalação (o instalar.ps1 faz o trabalho numa janela com o andamento) > concluir.
; Não precisa de Administrador: tudo vai para a pasta do usuário.

Unicode true
!ifndef VERSAO
  !define VERSAO "0.0.0"
!endif
!ifndef COMMIT
  !define COMMIT ""
!endif
!ifndef FONTE
  !error "Passe -DFONTE=<pasta com arquivos/ e doomresume.bundle> (use gerar_setup.sh)"
!endif
!ifndef SAIDA
  !define SAIDA "DoomResume-Setup-${VERSAO}.exe"
!endif

!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"
!include "WordFunc.nsh"
!include "Sections.nsh"
!include "x64.nsh"

Name "DoomResume ${VERSAO}"
VIProductVersion "${VERSAO}.0"
VIAddVersionKey /LANG=1046 "ProductName" "DoomResume"
VIAddVersionKey /LANG=1046 "CompanyName" "Caio (github.com/Saintcarmo1)"
VIAddVersionKey /LANG=1046 "LegalCopyright" "© 2026 Caio · Licença MIT"
VIAddVersionKey /LANG=1046 "FileDescription" "Instalador do DoomResume"
VIAddVersionKey /LANG=1046 "FileVersion" "${VERSAO}"
VIAddVersionKey /LANG=1046 "ProductVersion" "${VERSAO}"
OutFile "${SAIDA}"
InstallDir "$LOCALAPPDATA\Programs\DoomResume"
InstallDirRegKey HKCU "Software\DoomResume" "Pasta"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
BrandingText "DoomResume ${VERSAO} · © 2026 Caio"

!define CHAVE_DESINSTALAR "Software\Microsoft\Windows\CurrentVersion\Uninstall\DoomResume"
!define MUI_ICON "${FONTE}\arquivos\recursos\app\lancador\icone.ico"
!define MUI_UNICON "${FONTE}\arquivos\recursos\app\lancador\icone.ico"
!define MUI_ABORTWARNING
!define MUI_ABORTWARNING_TEXT "Parar a instalação do DoomResume?"

Var Perfil          ; auto, 3, 6, 8, 12, 24 ou personalizado
Var GpuNome
Var GpuMb
Var Recomendado
Var ModeloPers
Var VozPers
Var DesignCpu
Var FlagModelo
Var FlagArea
Var Dlg
Var R_auto
Var R_3
Var R_6
Var R_8
Var R_12
Var R_24
Var R_pers
Var C_modelo
Var C_voz
Var C_cpu

; ---------------------------------------------------------------- páginas
!define MUI_WELCOMEPAGE_TITLE "Instalar o DoomResume ${VERSAO}"
!define MUI_WELCOMEPAGE_TEXT "O DoomResume transforma PDFs, slides e fotos do caderno em vídeos curtos de estudo, tudo no seu computador.$\r$\n$\r$\nO instalador vai por etapas:$\r$\n  1. a pasta do programa$\r$\n  2. o perfil da sua placa de vídeo (3 a 24 GB, ou personalizado)$\r$\n  3. o que instalar$\r$\n  4. a instalação: Python, Git, FFmpeg, Ollama, bibliotecas de IA e o modelo do perfil$\r$\n$\r$\nPrecisa de internet, uns 30 GB livres e Windows 10 ou 11. Não precisa de Administrador. Se o DoomResume estiver aberto, feche antes de continuar."
!insertmacro MUI_PAGE_WELCOME

!define MUI_LICENSEPAGE_TEXT_TOP "Livre para usar e compartilhar (MIT), mantendo o crédito. Leia o aviso: você responde pelas músicas, gameplays e vozes que usar (clone só a sua voz ou com permissão)."
!define MUI_LICENSEPAGE_BUTTON "Continuar"
!define MUI_LICENSEPAGE_TEXT_BOTTOM "Criado por Caio · github.com/Saintcarmo1"
!insertmacro MUI_PAGE_LICENSE "${FONTE}\arquivos\LICENSE"

!define MUI_DIRECTORYPAGE_TEXT_TOP "Pasta do DoomResume. Tudo vai para ela: o Python com as bibliotecas de IA, o Ollama e os modelos (se o PC ainda não tiver), as vozes e os vídeos. Escolha um disco com uns 30 GB livres, de preferência um SSD; o C: quase não é usado. Para atualizar uma instalação, escolha a mesma pasta: seus vídeos, vozes e configurações ficam como estão."
!insertmacro MUI_PAGE_DIRECTORY

Page custom PaginaPlaca PaginaPlacaSair
Page custom PaginaPers PaginaPersSair

!define MUI_COMPONENTSPAGE_TEXT_TOP "Escolha o que instalar. Python, Git, FFmpeg, Ollama e as bibliotecas sempre são conferidos; o que você já tem fica como está."
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "DoomResume instalado"
!define MUI_FINISHPAGE_TEXT "Pronto! Na primeira abertura o DoomResume confere o PC e mostra um tutorial rápido.$\r$\n$\r$\nAs vozes naturais são preparadas dentro do programa, na página Vozes (uns 9 GB, só uma vez)."
!define MUI_FINISHPAGE_RUN "$INSTDIR\DoomResume.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o DoomResume"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\recursos\docs\Tutorial DoomResume.pdf"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Abrir o tutorial completo (PDF)"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "PortugueseBR"

; ---------------------------------------------------------------- placa de vídeo
Function .onInit
  StrCpy $Perfil "auto"
  StrCpy $ModeloPers "gemma4:12b"
  StrCpy $VozPers "1.7B"
  StrCpy $DesignCpu "0"
  StrCpy $GpuNome ""
  StrCpy $GpuMb "0"
  StrCpy $Recomendado "12"
  ; O setup é um programa de 32 bits: sem isto o Windows troca o System32 pelo SysWOW64, onde não
  ; existe o nvidia-smi, e a placa não era encontrada.
  ${DisableX64FSRedirection}
  StrCpy $3 "$SYSDIR\nvidia-smi.exe"
  ${IfNot} ${FileExists} $3
    StrCpy $3 "$PROGRAMFILES64\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
  ${EndIf}
  nsExec::ExecToStack '"$3" --query-gpu=name,memory.total --format=csv,noheader,nounits'
  Pop $0
  Pop $1
  ${EnableX64FSRedirection}
  ${If} $0 == "0"
    ${WordFind} "$1" "$\n" "+1" $1            ; só a primeira placa
    ${WordFind} "$1" ", " "+1" $GpuNome
    ${WordFind} "$1" ", " "-1" $GpuMb
    IntOp $GpuMb $GpuMb + 0
    ${If} $GpuMb >= 20480
      StrCpy $Recomendado "24"
    ${ElseIf} $GpuMb >= 11264
      StrCpy $Recomendado "12"
    ${ElseIf} $GpuMb >= 7680
      StrCpy $Recomendado "8"
    ${ElseIf} $GpuMb >= 5632
      StrCpy $Recomendado "6"
    ${Else}
      StrCpy $Recomendado "3"
    ${EndIf}
  ${EndIf}
FunctionEnd

Function PaginaPlaca
  !insertmacro MUI_HEADER_TEXT "Placa de vídeo" "Escolha os modelos de IA que cabem na memória da sua placa."
  nsDialogs::Create 1018
  Pop $Dlg
  ${If} $Dlg == error
    Abort
  ${EndIf}
  ${If} $GpuMb > 0
    IntOp $2 $GpuMb + 512
    IntOp $2 $2 / 1024
    ${NSD_CreateLabel} 0 0 100% 20u "Encontrei: $GpuNome com $2 GB. O perfil indicado é o de $Recomendado GB."
  ${Else}
    ${NSD_CreateLabel} 0 0 100% 20u "Não encontrei placa NVIDIA: o DoomResume funciona, mas bem mais devagar. Escolha o perfil de 3 a 4 GB ou o automático."
  ${EndIf}
  Pop $0
  ${NSD_CreateRadioButton} 0 24u 100% 12u "Automático: o DoomResume olha a placa e escolhe sozinho (recomendado)"
  Pop $R_auto
  ${NSD_CreateRadioButton} 0 38u 100% 12u "3 a 4 GB: Gemma 4 E2B (4 GB de download) e voz 0.6B. O mínimo; roteiros mais simples"
  Pop $R_3
  ${NSD_CreateRadioButton} 0 52u 100% 12u "6 GB: Gemma 4 E4B (6 GB) e voz 0.6B"
  Pop $R_6
  ${NSD_CreateRadioButton} 0 66u 100% 12u "8 GB: Gemma 4 E4B (6 GB) e voz 1.7B"
  Pop $R_8
  ${NSD_CreateRadioButton} 0 80u 100% 12u "12 GB: Gemma 4 12B (8 GB) e voz 1.7B. Ex.: RTX 3060 12 GB"
  Pop $R_12
  ${NSD_CreateRadioButton} 0 94u 100% 12u "24 GB ou mais: Gemma 4 26B (17 GB) e voz 1.7B. O melhor roteiro"
  Pop $R_24
  ${NSD_CreateRadioButton} 0 108u 100% 12u "Personalizado: eu escolho o modelo de IA e o tamanho da voz"
  Pop $R_pers
  ${NSD_CreateLabel} 0 124u 100% 12u "Dá para trocar depois em Opções avançadas > Placa de vídeo."
  Pop $0
  ${Select} $Perfil
    ${Case} "3"
      ${NSD_Check} $R_3
    ${Case} "6"
      ${NSD_Check} $R_6
    ${Case} "8"
      ${NSD_Check} $R_8
    ${Case} "12"
      ${NSD_Check} $R_12
    ${Case} "24"
      ${NSD_Check} $R_24
    ${Case} "personalizado"
      ${NSD_Check} $R_pers
    ${CaseElse}
      ${NSD_Check} $R_auto
  ${EndSelect}
  nsDialogs::Show
FunctionEnd

!macro LerRadio CONTROLE VALOR
  ${NSD_GetState} ${CONTROLE} $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $Perfil "${VALOR}"
  ${EndIf}
!macroend

Function PaginaPlacaSair
  StrCpy $Perfil "auto"
  !insertmacro LerRadio $R_3 "3"
  !insertmacro LerRadio $R_6 "6"
  !insertmacro LerRadio $R_8 "8"
  !insertmacro LerRadio $R_12 "12"
  !insertmacro LerRadio $R_24 "24"
  !insertmacro LerRadio $R_pers "personalizado"
FunctionEnd

; ---------------------------------------------------------------- personalizado
Function PaginaPers
  ${If} $Perfil != "personalizado"
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "Perfil personalizado" "Qualquer modelo do Ollama serve: para 24 GB ou mais, ou para placas bem pequenas."
  nsDialogs::Create 1018
  Pop $Dlg
  ${NSD_CreateLabel} 0 0 100% 12u "Modelo do Ollama que escreve os roteiros (e lê as fotos, se ele aceitar imagens):"
  Pop $0
  ${NSD_CreateText} 0 14u 60% 13u "$ModeloPers"
  Pop $C_modelo
  ${NSD_CreateLink} 62% 16u 38% 12u "Ver modelos em ollama.com"
  Pop $0
  ${NSD_OnClick} $0 AbrirOllama
  ${NSD_CreateLabel} 0 32u 100% 30u "Sugestões: gemma4:31b (24 GB), gemma4:26b (24 GB), gemma4:12b (12 GB), qwen3.5:9b (8 GB), gemma4:e4b-it-qat (6 GB), gemma4:e2b-it-qat (3 a 4 GB). Prefira modelos com 'vision' para ler fotos."
  Pop $0
  ${NSD_CreateLabel} 0 66u 100% 12u "Voz (Qwen3-TTS):"
  Pop $0
  ${NSD_CreateDropList} 0 79u 60% 60u ""
  Pop $C_voz
  ${NSD_CB_AddString} $C_voz "1.7B: a mais natural (uns 5 GB de placa)"
  ${NSD_CB_AddString} $C_voz "0.6B: mais leve (uns 3 GB de placa)"
  ${If} $VozPers == "0.6B"
    ${NSD_CB_SelectString} $C_voz "0.6B: mais leve (uns 3 GB de placa)"
  ${Else}
    ${NSD_CB_SelectString} $C_voz "1.7B: a mais natural (uns 5 GB de placa)"
  ${EndIf}
  ${NSD_CreateCheckbox} 0 100u 100% 12u "Criar as vozes no processador (placas com menos de 5 GB; é lento, mas só uma vez)"
  Pop $C_cpu
  ${If} $DesignCpu == "1"
    ${NSD_Check} $C_cpu
  ${EndIf}
  nsDialogs::Show
FunctionEnd

Function AbrirOllama
  ExecShell "open" "https://ollama.com/search"
FunctionEnd

Function PaginaPersSair
  ${NSD_GetText} $C_modelo $ModeloPers
  ${If} $ModeloPers == ""
    MessageBox MB_ICONEXCLAMATION "Escreva o nome de um modelo do Ollama (ex.: gemma4:12b)."
    Abort
  ${EndIf}
  ${NSD_GetText} $C_voz $0
  StrCpy $VozPers $0 4
  ${NSD_GetState} $C_cpu $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $DesignCpu "1"
  ${Else}
    StrCpy $DesignCpu "0"
  ${EndIf}
FunctionEnd

; ---------------------------------------------------------------- instalação
Section "-DoomResume" SecPrograma
  SectionIn RO
  ; Python com torch e bibliotecas (~6 GB), modelos de voz (~9 GB) e do Whisper (~2 GB)
  AddSize 17825792
  StrCpy $FlagModelo "-SemModelo"
  StrCpy $FlagArea "-SemAtalhoArea"
  SetOutPath "$INSTDIR"
  DetailPrint "Copiando o DoomResume ${VERSAO}..."
  File /r "${FONTE}\arquivos\*.*"
  RMDir /r "$INSTDIR\.github"   ; versões antigas do setup copiavam essa pasta (só serve no GitHub)
  SetOutPath "$INSTDIR\recursos"
  File "${FONTE}\doomresume.bundle"
  WriteRegStr HKCU "Software\DoomResume" "Pasta" "$INSTDIR"
SectionEnd

Section "Baixar o modelo de IA do perfil" SecModelo
  AddSize 8388608   ; o do perfil de 12 GB (de 4 a 17 GB, conforme a placa)
  StrCpy $FlagModelo ""
SectionEnd

Section "Atalho na Área de trabalho" SecArea
  StrCpy $FlagArea ""
SectionEnd

Section "-Instalar" SecFim
  SetOutPath "$INSTDIR"
  StrCpy $1 ""
  ${If} $Perfil == "personalizado"
    StrCpy $1 '-Modelo "$ModeloPers" -Voz "$VozPers"'
    ${If} $DesignCpu == "1"
      StrCpy $1 "$1 -DesignCpu"
    ${EndIf}
  ${EndIf}
  DetailPrint "Instalando Python, Git, FFmpeg, Ollama, bibliotecas e o modelo do perfil."
  DetailPrint "O andamento aparece aqui embaixo. Pode levar de 10 a 40 minutos, conforme a internet."
  ; sem janela preta: o PowerShell (o de 64 bits) roda escondido e cada linha aparece neste quadro
  ${DisableX64FSRedirection}
  nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\recursos\app\instalador\instalar.ps1" -SemAbrir -SemJanela $FlagModelo $FlagArea -Placa "$Perfil" $1 -Bundle "$INSTDIR\recursos\doomresume.bundle" -Commit "${COMMIT}" -PythonProprio'
  Pop $0
  ${EnableX64FSRedirection}
  ${If} $0 != "0"
    MessageBox MB_ICONEXCLAMATION "Alguma parte da instalação deu erro. O registro está em:$\r$\n$INSTDIR\recursos\instalador.log$\r$\n$\r$\nDá para rodar este instalador de novo: o que já foi instalado é pulado."
  ${EndIf}

  WriteUninstaller "$INSTDIR\Desinstalar DoomResume.exe"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "DisplayName" "DoomResume"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "Publisher" "Caio (github.com/Saintcarmo1)"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "DisplayIcon" "$INSTDIR\recursos\app\lancador\icone.ico"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "UninstallString" '"$INSTDIR\Desinstalar DoomResume.exe"'
  WriteRegStr HKCU "${CHAVE_DESINSTALAR}" "URLInfoAbout" "https://github.com/Saintcarmo1/doomresume"
  WriteRegDWORD HKCU "${CHAVE_DESINSTALAR}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE_DESINSTALAR}" "NoRepair" 1
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecModelo} "Baixa agora o modelo de IA do perfil escolhido (de 4 a 17 GB). Sem isso, o Verificar o PC baixa na primeira abertura."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecArea} "Cria o atalho do DoomResume na Área de trabalho. O do Menu Iniciar sempre é criado."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------- desinstalar
Section "Uninstall"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Apagar também os seus vídeos, vozes, gameplay, músicas e modelos baixados?$\r$\n$\r$\nNão = mantém tudo isso na pasta (dá para instalar de novo por cima depois)." IDYES apagar_tudo
  RMDir /r "$INSTDIR\recursos\app"
  RMDir /r "$INSTDIR\recursos\docs"
  RMDir /r "$INSTDIR\.git"
  Delete "$INSTDIR\DoomResume.exe"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\.gitattributes"
  Delete "$INSTDIR\.gitignore"
  Goto fim
  apagar_tudo:
  ; o Ollama e o Git que o instalador pôs dentro da pasta saem pelos desinstaladores deles
  IfFileExists "$INSTDIR\recursos\programas\Ollama\unins000.exe" 0 +2
    ExecWait '"$INSTDIR\recursos\programas\Ollama\unins000.exe" /VERYSILENT /NORESTART'
  IfFileExists "$INSTDIR\recursos\programas\Git\unins000.exe" 0 +2
    ExecWait '"$INSTDIR\recursos\programas\Git\unins000.exe" /VERYSILENT /NORESTART'
  ReadRegStr $0 HKCU "Environment" "OLLAMA_MODELS"
  StrLen $1 "$INSTDIR"
  StrCpy $2 $0 $1
  ${If} $2 == "$INSTDIR"
    DeleteRegValue HKCU "Environment" "OLLAMA_MODELS"
  ${EndIf}
  RMDir /r "$INSTDIR"
  fim:
  Delete "$DESKTOP\DoomResume.lnk"
  Delete "$SMPROGRAMS\DoomResume.lnk"
  Delete "$INSTDIR\Desinstalar DoomResume.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CHAVE_DESINSTALAR}"
  DeleteRegKey HKCU "Software\DoomResume"
  DetailPrint "Python, Git, FFmpeg e Ollama continuam instalados (outros programas podem usar)."
SectionEnd
