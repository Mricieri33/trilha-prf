#!/usr/bin/env bash
# Abre o app Coordenadas no navegador (http://127.0.0.1:8765).
cd "$(dirname "$0")"
exec python3 -m coordenadas "$@"
