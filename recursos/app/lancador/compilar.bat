@echo off
rem Compila o DoomResume.exe (lançador) com o Visual Studio. Rode no "Developer Command Prompt".
cd /d "%~dp0"
rc /nologo lancador.rc || exit /b 1
cl /nologo /O2 /DUNICODE /D_UNICODE lancador.c lancador.res user32.lib shell32.lib /Fe:..\..\..\DoomResume.exe /link /SUBSYSTEM:WINDOWS || exit /b 1
del lancador.obj lancador.res
echo DoomResume.exe pronto na pasta do programa.
