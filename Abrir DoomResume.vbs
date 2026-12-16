' Abre a interface do DoomResume sem nenhuma janela preta (nem a do .bat).
' Dica: clique com o botao direito > Enviar para > Area de trabalho (criar atalho).
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.Run "pythonw interface.py", 0, False
