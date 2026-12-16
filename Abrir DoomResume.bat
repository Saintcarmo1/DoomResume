@echo off
rem Abre a interface do DoomResume. De dois cliques neste arquivo.
rem O terminal fica minimizado: ele mostra o registro e fecha junto com a janela.
cd /d "%~dp0"
start "DoomResume" /min python interface.py
