@echo off
rem Abre a interface do DoomResume sem janela de terminal. De dois cliques neste arquivo.
rem O registro fica em interface.log. Para ver o terminal, rode: python interface.py
cd /d "%~dp0"
start "" pythonw interface.py
