/*
 * DoomResume.exe: abre a interface do DoomResume sem janela de terminal.
 *
 * É só um lançador: roda  pythonw recursos\app\interface.py  com o Python já instalado no PC.
 * O programa de verdade (e as IAs) ficam em recursos\, então uma atualização baixa só o que mudou.
 *
 * Qual Python usar, nesta ordem:
 *   1. o caminho escrito na primeira linha de recursos\python.txt (opcional, para casos especiais);
 *   2. o pythonw.exe do PATH (o mesmo que o comando "python" usa no terminal);
 *   3. o lançador pyw.exe do Python para Windows;
 *   4. as pastas onde o instalador do Python costuma colocá-lo.
 *
 * Compilar: veja compilar.sh (MinGW) ou compilar.bat (Visual Studio).
 */
#define WIN32_LEAN_AND_MEAN
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>

#define TITULO L"DoomResume"

static wchar_t pasta[MAX_PATH];  /* pasta do DoomResume.exe */

static int existe(const wchar_t *p) {
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static void erro(const wchar_t *msg) {
    MessageBoxW(NULL, msg, TITULO, MB_OK | MB_ICONERROR);
}

/* Primeira linha de recursos\python.txt (UTF-8), se existir. */
static int python_do_arquivo(wchar_t *saida) {
    wchar_t arq[MAX_PATH];
    char buf[MAX_PATH * 3] = {0};
    DWORD lidos = 0;
    _snwprintf(arq, MAX_PATH, L"%ls\\recursos\\python.txt", pasta);
    HANDLE h = CreateFileW(arq, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    ReadFile(h, buf, sizeof(buf) - 1, &lidos, NULL);
    CloseHandle(h);
    char *ini = buf;
    if ((unsigned char)ini[0] == 0xEF && (unsigned char)ini[1] == 0xBB && (unsigned char)ini[2] == 0xBF) ini += 3;
    for (char *c = ini; *c; c++) if (*c == '\r' || *c == '\n') { *c = 0; break; }
    while (*ini == ' ' || *ini == '"') ini++;
    size_t n = strlen(ini);
    while (n && (ini[n - 1] == ' ' || ini[n - 1] == '"')) ini[--n] = 0;
    if (!n || !MultiByteToWideChar(CP_UTF8, 0, ini, -1, saida, MAX_PATH)) return 0;
    return existe(saida);
}

/* Procura no PATH, ignorando os atalhos da Microsoft Store (que só abrem a loja). */
static int no_path(const wchar_t *nome, wchar_t *saida) {
    if (!SearchPathW(NULL, nome, NULL, MAX_PATH, saida, NULL)) return 0;
    return wcsstr(saida, L"\\WindowsApps\\") == NULL;
}

static int em_pastas_comuns(wchar_t *saida) {
    static const wchar_t *versoes[] = {L"312", L"313", L"311", L"310"};
    wchar_t local[MAX_PATH], prog[MAX_PATH];
    if (!GetEnvironmentVariableW(L"LOCALAPPDATA", local, MAX_PATH)) local[0] = 0;
    if (!GetEnvironmentVariableW(L"ProgramFiles", prog, MAX_PATH)) prog[0] = 0;
    for (int i = 0; i < 4; i++) {
        const wchar_t *v = versoes[i];
        _snwprintf(saida, MAX_PATH, L"%ls\\Programs\\Python\\Python%ls\\pythonw.exe", local, v);
        if (existe(saida)) return 1;
        _snwprintf(saida, MAX_PATH, L"%ls\\Python\\pythoncore-3.%ls-64\\pythonw.exe", local, v + 1);
        if (existe(saida)) return 1;
        _snwprintf(saida, MAX_PATH, L"%ls\\Python%ls\\pythonw.exe", prog, v);
        if (existe(saida)) return 1;
    }
    return 0;
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE ant, PWSTR args, int mostrar) {
    (void)inst; (void)ant; (void)mostrar;
    wchar_t python[MAX_PATH], script[MAX_PATH], cmd[MAX_PATH * 3 + 64];

    GetModuleFileNameW(NULL, pasta, MAX_PATH);
    wchar_t *barra = wcsrchr(pasta, L'\\');
    if (barra) *barra = 0;

    _snwprintf(script, MAX_PATH, L"%ls\\recursos\\app\\interface.py", pasta);
    if (!existe(script)) {
        erro(L"Não encontrei recursos\\app\\interface.py.\n\n"
             L"O DoomResume.exe precisa ficar na mesma pasta que a pasta \"recursos\".");
        return 1;
    }

    if (!python_do_arquivo(python) && !no_path(L"pythonw.exe", python) &&
        !no_path(L"pyw.exe", python) && !em_pastas_comuns(python)) {
        /* Primeira vez neste PC: oferece o instalador (Python, FFmpeg, Ollama, bibliotecas e atalhos). */
        wchar_t ps1[MAX_PATH], linha[MAX_PATH * 2];
        _snwprintf(ps1, MAX_PATH, L"%ls\\recursos\\app\\instalador\\instalar.ps1", pasta);
        if (existe(ps1) && MessageBoxW(NULL,
                L"Falta instalar o Python e outros programas que o DoomResume usa.\n\n"
                L"Instalar agora? Leva de 10 a 30 minutos e precisa de internet. "
                L"Uma janela mostra o andamento e o DoomResume abre sozinho no fim.",
                TITULO, MB_YESNO | MB_ICONQUESTION) == IDYES) {
            _snwprintf(linha, sizeof(linha) / sizeof(linha[0]),
                       L"-NoProfile -ExecutionPolicy Bypass -File \"%ls\"", ps1);
            ShellExecuteW(NULL, L"open", L"powershell.exe", linha, pasta, SW_SHOWNORMAL);
            return 0;
        }
        erro(L"Não encontrei o Python 3.12 neste PC.\n\n"
             L"Rode o instalador: botão direito em recursos\\app\\instalador\\instalar.ps1 > Executar com o "
             L"PowerShell. Ou escreva o caminho do pythonw.exe na primeira linha de recursos\\python.txt.");
        return 1;
    }

    /* Repassa argumentos extras (ex.: --navegador) para a interface. */
    _snwprintf(cmd, sizeof(cmd) / sizeof(cmd[0]), L"\"%ls\" \"%ls\" %ls", python, script, args ? args : L"");

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    if (!CreateProcessW(python, cmd, NULL, NULL, FALSE, 0, NULL, pasta, &si, &pi)) {
        erro(L"Não consegui abrir o Python. Tente de novo; se continuar, rode no terminal:\n\n"
             L"python recursos\\app\\interface.py");
        return 1;
    }

    /* Se a interface fechar logo de cara com erro, avisa em vez de sumir sem explicação. */
    DWORD codigo = 0;
    if (WaitForSingleObject(pi.hProcess, 6000) == WAIT_OBJECT_0 && GetExitCodeProcess(pi.hProcess, &codigo) && codigo != 0) {
        erro(L"O DoomResume fechou com erro ao abrir.\n\n"
             L"O motivo está no fim do arquivo recursos\\interface.log.\n"
             L"Para ver na hora, rode no terminal: python recursos\\app\\interface.py");
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
