#!/usr/bin/env bash
# ============================================================
#  Cloudflare doimiy tunnel + domen ulash
#
#  Oldindan bajarilishi kerak:
#    1) Cloudflare'da bepul hisob ochilgan
#    2) Domen Cloudflare'ga qo'shilgan (Add a site)
#    3) Domen NS serverlari Cloudflare bergan NS'larga almashtirilgan
#       va "Active" holatiga o'tgan
#
#  Ishga tushirish:  ./deploy/tunnel-setup.sh front-ofis.uz
#  Holat:            ./deploy/tunnel-setup.sh --status
#  O'chirish:        ./deploy/tunnel-setup.sh --remove
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; BLUE='\033[0;34m'; NC='\033[0m'
info() { echo -e "${BLUE}▸${NC} $*"; }
ok()   { echo -e "${GREEN}✅${NC} $*"; }
warn() { echo -e "${YELLOW}⚠️ ${NC} $*"; }
err()  { echo -e "${RED}❌${NC} $*" >&2; }
step() { echo; echo -e "${BLUE}━━━ $* ━━━${NC}"; }

TUNNEL_NAME=frontofis
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ---------------------- Yordamchi rejimlar ----------------------
if [[ "${1:-}" == "--status" ]]; then
    sudo systemctl status cloudflared --no-pager -l | head -20 || true
    echo; cloudflared tunnel list 2>/dev/null || true
    exit 0
fi

if [[ "${1:-}" == "--remove" ]]; then
    sudo systemctl stop cloudflared 2>/dev/null || true
    sudo cloudflared service uninstall 2>/dev/null || true
    ok "Doimiy tunnel o'chirildi."
    exit 0
fi

DOMAIN="${1:-}"
if [[ -z "$DOMAIN" ]]; then
    err "Domenni ko'rsating.  Masalan:  ./deploy/tunnel-setup.sh front-ofis.uz"
    exit 1
fi
DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN%%/*}"

# ---------------------- 1. cloudflared ----------------------
step "1/7  cloudflared"
if ! command -v cloudflared >/dev/null 2>&1; then
    ARCH=$(dpkg --print-architecture)
    TMP=/tmp/cloudflared.deb
    if curl -fsSL --retry 3 -o "$TMP" \
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${ARCH}.deb"; then
        sudo dpkg -i "$TMP" >/dev/null; rm -f "$TMP"
    else
        sudo mkdir -p --mode=0755 /usr/share/keyrings
        curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
            | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
        echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
            | sudo tee /etc/apt/sources.list.d/cloudflared.list >/dev/null
        sudo apt-get update -qq && sudo apt-get install -y cloudflared
    fi
fi
ok "$(cloudflared --version | head -1)"

# ---------------------- 2. Cloudflare hisobiga kirish ----------------------
step "2/7  Cloudflare hisobiga kirish"
if [[ ! -f "$HOME/.cloudflared/cert.pem" ]]; then
    warn "Quyida havola chiqadi. Uni NUSXALAB, o'z brauzeringizda oching"
    warn "va ${DOMAIN} domenini tanlab, «Authorize» tugmasini bosing."
    echo
    cloudflared tunnel login
fi
[[ -f "$HOME/.cloudflared/cert.pem" ]] || { err "Avtorizatsiya bajarilmadi."; exit 1; }
ok "Cloudflare hisobi ulandi"

# ---------------------- 3. Tunnel yaratish ----------------------
step "3/7  Tunnel"
if cloudflared tunnel list 2>/dev/null | awk '{print $2}' | grep -qx "$TUNNEL_NAME"; then
    ok "Tunnel «$TUNNEL_NAME» allaqachon mavjud"
else
    cloudflared tunnel create "$TUNNEL_NAME"
    ok "Tunnel «$TUNNEL_NAME» yaratildi"
fi
TUNNEL_ID=$(cloudflared tunnel list --output json 2>/dev/null \
    | python3 -c "import sys,json;print(next(t['id'] for t in json.load(sys.stdin) if t['name']=='$TUNNEL_NAME'))")
ok "ID: $TUNNEL_ID"

# ---------------------- 4. DNS yozuvlari ----------------------
step "4/7  DNS yozuvlari"
cloudflared tunnel route dns --overwrite-dns "$TUNNEL_NAME" "$DOMAIN"      && ok "$DOMAIN → tunnel"
cloudflared tunnel route dns --overwrite-dns "$TUNNEL_NAME" "www.$DOMAIN"  && ok "www.$DOMAIN → tunnel"

# ---------------------- 5. Konfiguratsiya ----------------------
step "5/7  Konfiguratsiya"
sudo mkdir -p /etc/cloudflared
sudo cp "$HOME/.cloudflared/${TUNNEL_ID}.json" /etc/cloudflared/
sudo cp "$HOME/.cloudflared/cert.pem" /etc/cloudflared/ 2>/dev/null || true
sudo chmod 600 /etc/cloudflared/${TUNNEL_ID}.json

sudo tee /etc/cloudflared/config.yml >/dev/null <<EOF
# Yoshlar Front-Ofislari — Cloudflare tunnel
tunnel: ${TUNNEL_ID}
credentials-file: /etc/cloudflared/${TUNNEL_ID}.json
no-autoupdate: true
metrics: 127.0.0.1:20241

ingress:
  - hostname: ${DOMAIN}
    service: http://localhost:80
    originRequest:
      connectTimeout: 30s
      noTLSVerify: true
  - hostname: www.${DOMAIN}
    service: http://localhost:80
    originRequest:
      connectTimeout: 30s
      noTLSVerify: true
  - service: http_status:404
EOF
ok "/etc/cloudflared/config.yml yozildi"

# ---------------------- 6. Xizmat sifatida o'rnatish ----------------------
step "6/7  Xizmat"
# Tez tunnel ishlab turgan bo'lsa — to'xtatamiz
sudo systemctl stop cloudflared-quick 2>/dev/null || true
sudo systemctl disable cloudflared-quick 2>/dev/null || true

sudo systemctl stop cloudflared 2>/dev/null || true
sudo cloudflared service uninstall >/dev/null 2>&1 || true
sudo cloudflared --config /etc/cloudflared/config.yml service install
sudo systemctl enable cloudflared >/dev/null 2>&1
sudo systemctl restart cloudflared
sleep 4
if systemctl is-active --quiet cloudflared; then
    ok "cloudflared xizmati ishlayapti"
else
    err "Xizmat ishga tushmadi:  sudo journalctl -u cloudflared -n 50 --no-pager"
    exit 1
fi

# ---------------------- 7. .env va konteynerlar ----------------------
step "7/7  Sozlamalarni yangilash"
cd "$PROJECT_DIR"
if [[ -f .env ]]; then
    cp .env ".env.bak.$(date +%Y%m%d%H%M%S)"
    sed -i "s|^DOMAIN=.*|DOMAIN=${DOMAIN}|" .env
    sed -i "s|^CORS_ORIGINS=.*|CORS_ORIGINS=https://${DOMAIN},https://www.${DOMAIN}|" .env
    grep -q '^DOMAIN=' .env || echo "DOMAIN=${DOMAIN}" >> .env
    grep -q '^CORS_ORIGINS=' .env || echo "CORS_ORIGINS=https://${DOMAIN},https://www.${DOMAIN}" >> .env
    ok ".env yangilandi (zaxira nusxasi saqlandi)"
    docker compose up -d >/dev/null && ok "Konteynerlar yangi sozlama bilan qayta ishga tushdi"
else
    warn ".env topilmadi — DOMAIN va CORS_ORIGINS ni qo'lda yozing"
fi

# ---------------------- Yakun ----------------------
echo
echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
echo -e "  Sayt manzili:  ${GREEN}https://${DOMAIN}${NC}"
echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
echo
echo "  DNS tarqalishi 1-5 daqiqa vaqt olishi mumkin."
echo
warn "Cloudflare panelida tekshiring:"
echo -e "   • SSL/TLS → Overview → rejim: ${GREEN}Full${NC}"
echo -e "   • SSL/TLS → Edge Certificates → «Always Use HTTPS»: ${GREEN}On${NC}"
echo
echo "  Diqqat: SSL'ni Cloudflare beradi — ./deploy/enable-ssl.sh KERAK EMAS."
echo "  Holat:  ./deploy/tunnel-setup.sh --status"
