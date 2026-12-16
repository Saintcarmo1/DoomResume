"""Aviso do Windows (a notificação que aparece no canto da tela) quando um trabalho termina.

Usa o PowerShell que já vem no Windows 10/11, sem instalar nada. Em outro sistema, ou se der
qualquer erro, simplesmente não avisa: a própria janela do programa também mostra o resultado.
"""
from __future__ import annotations

import os
import subprocess
import sys

# Os textos vão por variável de ambiente para nada do título virar comando do PowerShell.
_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$modelo = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textos = $modelo.GetElementsByTagName('text')
$textos.Item(0).AppendChild($modelo.CreateTextNode($env:DOOMRESUME_TITULO)) > $null
$textos.Item(1).AppendChild($modelo.CreateTextNode($env:DOOMRESUME_TEXTO)) > $null
$aviso = [Windows.UI.Notifications.ToastNotification]::new($modelo)
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($aviso)
"""


def notificar(titulo: str, texto: str) -> bool:
    """Mostra o aviso sem esperar por ele. Devolve False quando não dá para avisar aqui."""
    if sys.platform != "win32":
        return False
    env = {**os.environ, "DOOMRESUME_TITULO": titulo[:120], "DOOMRESUME_TEXTO": texto[:250]}
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", _SCRIPT],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True
    except OSError:
        return False
