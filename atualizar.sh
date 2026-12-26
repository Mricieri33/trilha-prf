#!/usr/bin/env bash
# Atualiza a Trilha PRF: para o servidor, baixa a versão nova (git pull) e liga de novo.
#   ./atualizar.sh                    para, atualiza e liga (abre o navegador)
#   ./atualizar.sh --sem-navegador    igual, mas sem abrir o navegador
# No fim, o app abre sozinho no navegador já na versão nova (o navegador sempre pega os arquivos novos).
# Seus dados (dados/, backup/, arquivos/) não são mexidos.
set -uo pipefail

# Tudo dentro de uma função: o bash lê o script inteiro antes de rodar, então o git pull
# pode trocar este arquivo no meio da execução sem quebrar nada.
principal() {

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJ" || exit 1
SERVICO="trilha-prf.service"

servico_instalado() {
  command -v systemctl >/dev/null 2>&1 && [ -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/$SERVICO" ]
}

# PIDs de servidores desta pasta (python -m coordenadas rodando aqui), para não mexer em outros programas.
pids_do_app() {
  local pid
  for pid in $(pgrep -f "[-]m coordenadas" 2>/dev/null); do
    [ "$pid" = "$$" ] && continue
    if [ "$(readlink -f "/proc/$pid/cwd" 2>/dev/null)" = "$PROJ" ]; then echo "$pid"; fi
  done
}

echo "1/4 Parando o servidor..."
USOU_SERVICO=0
if servico_instalado && systemctl --user is-active --quiet "$SERVICO"; then
  systemctl --user stop "$SERVICO" && USOU_SERVICO=1 && echo "    serviço parado."
fi
PIDS="$(pids_do_app)"
if [ -n "$PIDS" ]; then
  # shellcheck disable=SC2086
  kill $PIDS 2>/dev/null
  for _ in 1 2 3 4 5 6 7 8 9 10; do [ -z "$(pids_do_app)" ] && break; sleep 0.5; done
  if [ -n "$(pids_do_app)" ]; then
    # shellcheck disable=SC2046
    kill -9 $(pids_do_app) 2>/dev/null
  fi
  echo "    servidor parado."
else
  [ "$USOU_SERVICO" = 1 ] || echo "    nenhum servidor rodando."
fi

echo "2/4 Baixando a versão nova (git pull)..."
if git pull --ff-only origin main; then
  echo "    atualizado."
else
  echo "    ATENÇÃO: o git pull não concluiu (veja a mensagem acima). Vou ligar a versão que você já tem."
fi

echo "3/4 Conferindo dependências..."
if [ ! -d .venv ]; then python3 -m venv .venv || { echo "    não consegui criar o ambiente .venv"; exit 1; }; fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt || echo "    ATENÇÃO: o pip não concluiu. Se o app não abrir, rode: pip install -r requirements.txt"

# porta (padrão 8765; muda se você passar --porta N) e se deve abrir o navegador
PORTA=8765; ABRIR=1; ARGS=("$@")
for i in "${!ARGS[@]}"; do
  [ "${ARGS[$i]}" = "--porta" ] && PORTA="${ARGS[$((i+1))]:-8765}"
  [ "${ARGS[$i]}" = "--sem-navegador" ] && ABRIR=0
done

abrir_navegador() {
  local url="http://127.0.0.1:$PORTA/" t
  for t in $(seq 1 30); do
    if python3 -c "import urllib.request,sys; urllib.request.urlopen('$url', timeout=1)" 2>/dev/null; then break; fi
    sleep 0.5
  done
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$url" >/dev/null 2>&1 &
  elif command -v open >/dev/null 2>&1; then open "$url" >/dev/null 2>&1 &
  else echo "    abra $url no navegador"; fi
}

echo "4/4 Ligando o servidor..."
if [ "$USOU_SERVICO" = 1 ]; then
  systemctl --user start "$SERVICO" && echo "    serviço ligado."
  if [ "$ABRIR" = 1 ]; then abrir_navegador; echo "    app aberto no navegador, já na versão nova."; else echo "    abra http://127.0.0.1:$PORTA/"; fi
else
  exec python3 -m coordenadas "$@"
fi
}

principal "$@"
exit $?
