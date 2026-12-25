#!/usr/bin/env bash
# Liga o servidor da Trilha PRF sozinho quando você entra no computador (Linux).
#   ./autostart.sh instalar          (A) serviço do systemd do seu usuário: liga ao entrar, reinicia se cair
#   ./autostart.sh instalar-atalho   (B) atalho de inicialização da área de trabalho: liga ao entrar e abre o navegador
#   ./autostart.sh remover           desliga e apaga A e B
#   ./autostart.sh status            mostra se está rodando
#   ./autostart.sh simular           só mostra o que seria criado, sem mexer em nada
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORTA="${PORTA:-8765}"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT="$UNIT_DIR/trilha-prf.service"
AUTO_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
ATALHO="$AUTO_DIR/trilha-prf.desktop"

python_do_projeto() {
  if [ -x "$PROJ/.venv/bin/python" ]; then echo "$PROJ/.venv/bin/python"; else command -v python3; fi
}

texto_servico() {
  cat <<UNIT
[Unit]
Description=Trilha PRF (servidor local)

[Service]
Type=simple
WorkingDirectory=$PROJ
ExecStart=$(python_do_projeto) -m coordenadas --sem-navegador --porta $PORTA
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
UNIT
}

texto_atalho() {
  cat <<DESK
[Desktop Entry]
Type=Application
Name=Trilha PRF
Comment=Liga o servidor da Trilha PRF e abre o app
Path=$PROJ
Exec=$(python_do_projeto) -m coordenadas --porta $PORTA
Terminal=false
X-GNOME-Autostart-enabled=true
DESK
}

porta_em_uso() {
  (exec 3<>"/dev/tcp/127.0.0.1/$PORTA") 2>/dev/null && return 0 || return 1
}

case "${1:-}" in
  instalar)
    command -v systemctl >/dev/null || { echo "systemctl não encontrado. Use: ./autostart.sh instalar-atalho"; exit 1; }
    if porta_em_uso; then echo "Aviso: a porta $PORTA já está em uso (app aberto agora?). Pare o servidor manual com Ctrl+C; o serviço assume na próxima vez."; fi
    mkdir -p "$UNIT_DIR"
    texto_servico > "$UNIT"
    systemctl --user daemon-reload
    systemctl --user enable trilha-prf.service
    if porta_em_uso; then
      echo "Serviço instalado e ativado. Vai ligar no seu próximo login."
    else
      systemctl --user start trilha-prf.service
      echo "Serviço instalado, ativado e ligado agora."
    fi
    echo "Abra: http://127.0.0.1:$PORTA   (Para ligar mesmo antes do login, rode uma vez: sudo loginctl enable-linger $(id -un))"
    ;;
  instalar-atalho)
    mkdir -p "$AUTO_DIR"
    texto_atalho > "$ATALHO"
    chmod +x "$ATALHO"
    echo "Atalho criado em $ATALHO. O app liga e abre o navegador no seu próximo login."
    ;;
  remover)
    if command -v systemctl >/dev/null && [ -f "$UNIT" ]; then
      systemctl --user disable --now trilha-prf.service 2>/dev/null || true
      rm -f "$UNIT"
      systemctl --user daemon-reload
      echo "Serviço removido."
    fi
    if [ -f "$ATALHO" ]; then rm -f "$ATALHO"; echo "Atalho removido."; fi
    echo "Pronto. Seus dados (dados/, backup/, arquivos/) não foram mexidos."
    ;;
  status)
    if command -v systemctl >/dev/null && [ -f "$UNIT" ]; then systemctl --user --no-pager status trilha-prf.service || true; fi
    [ -f "$ATALHO" ] && echo "Atalho de inicialização: ativo ($ATALHO)"
    if porta_em_uso; then echo "Servidor respondendo em http://127.0.0.1:$PORTA"; else echo "Servidor NÃO está respondendo na porta $PORTA"; fi
    ;;
  simular)
    echo "=== $UNIT ==="; texto_servico
    echo; echo "=== $ATALHO ==="; texto_atalho
    ;;
  *)
    sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
