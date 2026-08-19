#!/usr/bin/env bash
# Identifica o módulo de câmera USB do olho do WALL-E.
#
# Rode em qualquer máquina Linux (PC ou Raspberry Pi) com a câmera plugada.
# Objetivo: descobrir chipset, resoluções, formatos e taxas REAIS suportadas —
# isso determina a plataforma de processamento e o orçamento de banda/CPU.
#
#   chmod +x tools/identificar_camera.sh && ./tools/identificar_camera.sh
#
# Salve a saída inteira: ./tools/identificar_camera.sh | tee camera-info.txt

set -uo pipefail

sec() { printf '\n\033[1m=== %s ===\033[0m\n' "$1"; }
falta() { printf '  (!) %s não encontrado — instale com: %s\n' "$1" "$2"; }

sec "1. Dispositivos USB"
if command -v lsusb >/dev/null 2>&1; then
    lsusb
    echo
    echo "Procure a linha da câmera. O par VID:PID (ex: 1908:2311) identifica o"
    echo "chipset — pesquise por ele para achar datasheet e suporte no kernel."
else
    falta lsusb "sudo apt install usbutils"
fi

sec "2. Detalhe USB da câmera (descritores UVC)"
if command -v lsusb >/dev/null 2>&1; then
    # -v em todos os devices é ruidoso; filtra só os que declaram classe Video
    for dev in $(lsusb | grep -iE 'cam|video|uvc' | awk '{print $2":"$4}' | tr -d ':' | sed 's/\(...\)\(...\)/\1 \2/'); do :; done
    sudo lsusb -v 2>/dev/null | grep -iE -A4 'bInterfaceClass.*14 Video|iProduct|bcdUSB|MaxPower' | head -60 \
        || echo "  (rode com sudo para ver os descritores completos)"
fi

sec "3. Nós de vídeo presentes"
ls -l /dev/video* 2>/dev/null || echo "  Nenhum /dev/video* — a câmera NÃO enumerou. Ver seção 6."

sec "4. Formatos, resoluções e FPS suportados"
if command -v v4l2-ctl >/dev/null 2>&1; then
    for d in /dev/video*; do
        [ -e "$d" ] || continue
        echo "--- $d ---"
        v4l2-ctl -d "$d" --info 2>/dev/null | grep -E 'Card type|Driver name|Bus info'
        v4l2-ctl -d "$d" --list-formats-ext 2>/dev/null
        echo
    done
else
    falta v4l2-ctl "sudo apt install v4l-utils"
fi

sec "5. Controles disponíveis (exposição, ganho, etc.)"
if command -v v4l2-ctl >/dev/null 2>&1 && [ -e /dev/video0 ]; then
    v4l2-ctl -d /dev/video0 --list-ctrls 2>/dev/null
fi

sec "6. Kernel — enumeração e erros"
dmesg 2>/dev/null | grep -iE 'usb|uvc|video' | tail -25 \
    || echo "  (rode com sudo para ler o dmesg)"

cat <<'EOF'

=== O QUE OLHAR NA SAÍDA ===

  MJPEG na lista de formatos?
      SIM  -> ótimo. A câmera comprime no próprio módulo. Libera banda USB e
              CPU, viabiliza resolução maior em hardware fraco.
      NÃO (só YUYV) -> atenção. YUYV a 720p ≈ 27 MB/s no barramento e o
              processador paga o custo. Nesse caso, planeje 640x480.

  Resolução máxima com FPS utilizável (>= 15 fps)
      É esse o número que importa, não a resolução máxima absoluta —
      muitos módulos anunciam 1080p a 5 fps, o que é inútil para tracking.

  MaxPower nos descritores
      Consumo declarado. Entra no orçamento de energia junto com o SBC.

  Nada em /dev/video*?
      A emenda do cabo USB é a primeira suspeita (ver docs). Teste o módulo
      com um cabo curto e íntegro antes de concluir que o módulo tem defeito.
EOF
