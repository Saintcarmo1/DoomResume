#!/bin/sh
# Compila o DoomResume.exe (lançador) com MinGW, no Linux ou no MSYS2.
#   Ubuntu: sudo apt install gcc-mingw-w64-x86-64
set -e
cd "$(dirname "$0")"
x86_64-w64-mingw32-windres lancador.rc -O coff -o lancador.res
x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -static -Wall -Wextra \
  lancador.c lancador.res -lshell32 -o ../../../DoomResume.exe
rm -f lancador.res
echo "DoomResume.exe pronto na pasta do programa."
