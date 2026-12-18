#!/usr/bin/env bash
# ============================================================
#  Cloudflare "tez tunnel" — domensiz, port ochmasdan
#  Saytni bir zumda internetga chiqaradi va vaqtinchalik
#  https://xxxx.trycloudflare.com havolasini beradi.
#
#  Ishga tushirish (serverda):  ./deploy/tunnel-quick.sh
#  To'xtatish:                  ./deploy/tunnel-quick.sh --stop
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; BLUE='\033[0;34m'; NC='\033[0m'
info() { echo -e "${BLUE}▸${NC} $*"; }
ok()   { echo -e "${GREEN}✅${NC} $*"; }
warn() { echo -e "${YELLOW}⚠️ ${NC} $*"; }
err()  { echo -e "${RED}❌${NC} $*" >&2; }

SERVICE=cloudflared-quick
LOG=/var/log/cloudflared-quick.log

# ---------------------- To'xtatish rejimi ----------------------
if [[ "${1:-}" == "--stop" ]]; then
    sudo systemctl stop  "$SERVICE" 2>/dev/null || true
    sudo systemctl disable "$SERVICE" 2>/dev/null || true
    ok "Tez tunnel to'xtatildi."
    exit 0
fi

if [[ "${1:-}" == "--url" ]]; then
    grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" 2>/dev/null | tail -1 \
        || err "Havola topilmadi. Avval skriptni oddiy ishga tushiring."
    exit 0
fi

# ---------------------- 1. cloudflared o'rnatish ----------------------
if ! command -v cloudflared >/dev/null 2>&1; then
    info "cloudflared o'rnatilmoqda…"
    ARCH=$(dpkg --print-architecture)   # amd64 yoki arm64
    TMP=/tmp/cloudflared.deb
    if curl -fsSL --retry 3 -o "$TMP" \
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${ARCH}.deb"; then
        sudo dpkg -i "$TMP" >/dev/null
        rm -f "$TMP"
    else
        warn "GitHub'dan yuklab bo'lmadi, Cloudflare omboridan urinamiz…"
        sudo mkdir -p --mode=0755 /usr/share/keyrings
        curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
            | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
        echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
            | sudo tee /etc/apt/sources.list.d/cloudflared.list >/dev/null
        sudo apt-get update -qq && sudo apt-get install -y cloudflared
    fi
fi
ok "cloudflared: $(cloudflared --version 2>/dev/null | head -1)"

# ---------------------- 2. Sayt ishlayotganini tekshirish ----------------------
if ! curl -fsS -o /dev/null --max-time 5 http://localhost:80; then
    err "http://localhost:80 javob bermayapti. Avval:  docker compose up -d"
    exit 1
fi
ok "Sayt localhost:80 da ishlayapti"

# ---------------------- 3. systemd xizmati ----------------------
info "Tunnel xizmati sozlanmoqda…"
sudo tee /etc/systemd/system/${SERVICE}.service >/dev/null <<EOF
[Unit]
Description=Cloudflare tez tunnel (frontofis)
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=simple
ExecStartPre=/bin/sh -c 'echo "" > ${LOG}'
ExecStart=/usr/bin/cloudflared tunnel --no-autoupdate --url http://localhost:80 --logfile ${LOG}
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo touch "$LOG"; sudo chmod 644 "$LOG"
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE" >/dev/null 2>&1
sudo systemctl restart "$SERVICE"

# ---------------------- 4. Havolani kutish ----------------------
info "Havola olinmoqda…"
URL=""
for _ in $(seq 1 30); do
    sleep 2
    URL=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" 2>/dev/null | tail -1 || true)
    [[ -n "$URL" ]] && break
done

echo
if [[ -n "$URL" ]]; then
    echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
    echo -e "  Saytingiz internetda:"
    echo -e "  ${GREEN}${URL}${NC}"
    echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
    echo
    warn "Bu VAQTINCHALIK havola: tunnel qayta ishga tushsa o'zgaradi."
    warn "Doimiy manzil uchun domen kelgach:  ./deploy/tunnel-setup.sh <domen>"
    echo
    echo "  Havolani qayta ko'rish:  ./deploy/tunnel-quick.sh --url"
    echo "  To'xtatish:              ./deploy/tunnel-quick.sh --stop"
else
    err "Havola topilmadi. Jurnalga qarang:  sudo tail -50 ${LOG}"
    exit 1
fi
