#!/usr/bin/env python3
"""
Teste prático da câmera USB do olho do WALL-E.

O `identificar_camera.sh` lê o que o módulo *declara* suportar. Este script mede
o que ele *entrega de fato* — que costuma ser bem diferente. Módulos baratos
anunciam 1080p e entregam 6 fps, ou aceitam o modo sem erro e devolvem outra
resolução silenciosamente.

Uso:
    python3 tools/testar_camera.py                      # varredura padrão
    python3 tools/testar_camera.py --device 2           # outro /dev/videoN
    python3 tools/testar_camera.py --modos 640x480      # só um modo
    python3 tools/testar_camera.py --sem-amostras       # não salvar PNGs

Requer: opencv-python  (pip install opencv-python)
"""

import argparse
import sys
import time
from pathlib import Path

try:
    import cv2
except ImportError:
    cv2 = None  # só é fatal na hora de capturar; --help continua funcionando


# Modos que interessam ao projeto, do mais leve ao mais pesado.
MODOS_PADRAO = [(320, 240), (640, 480), (800, 600), (1280, 720), (1920, 1080)]

# Abaixo disso, tracking fica instável e a resposta do servo vira solavanco.
FPS_MINIMO_UTIL = 15.0

QUADROS_AQUECIMENTO = 10   # auto-exposição/ganho estabilizarem
QUADROS_MEDIDOS = 60       # amostra para a média de FPS


def parse_modo(txt):
    try:
        largura, altura = txt.lower().split("x")
        return int(largura), int(altura)
    except ValueError:
        raise argparse.ArgumentTypeError(f"modo inválido: {txt!r} (use LARGURAxALTURA)")


def fourcc_legivel(cap):
    valor = int(cap.get(cv2.CAP_PROP_FOURCC))
    if not valor:
        return "?"
    return "".join(chr((valor >> 8 * i) & 0xFF) for i in range(4)).strip() or "?"


def medir(cap, largura, altura, salvar_em=None):
    """Testa um modo. Devolve dict com o resultado, ou None se não abriu."""
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, largura)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, altura)

    for _ in range(QUADROS_AQUECIMENTO):
        if not cap.read()[0]:
            return None

    ok, quadro = cap.read()
    if not ok or quadro is None:
        return None

    altura_real, largura_real = quadro.shape[:2]

    inicio = time.perf_counter()
    lidos = 0
    for _ in range(QUADROS_MEDIDOS):
        if cap.read()[0]:
            lidos += 1
    decorrido = time.perf_counter() - inicio
    fps = lidos / decorrido if decorrido > 0 else 0.0

    resultado = {
        "pedido": (largura, altura),
        "real": (largura_real, altura_real),
        "fps": fps,
        "fourcc": fourcc_legivel(cap),
        "fps_declarado": cap.get(cv2.CAP_PROP_FPS),
        "perdidos": QUADROS_MEDIDOS - lidos,
    }

    if salvar_em is not None:
        caminho = salvar_em / f"amostra_{largura_real}x{altura_real}.png"
        cv2.imwrite(str(caminho), quadro)
        resultado["amostra"] = caminho

    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", type=int, default=0, help="índice de /dev/videoN (padrão: 0)")
    ap.add_argument("--modos", type=parse_modo, nargs="+", default=MODOS_PADRAO,
                    help="modos a testar, ex: 640x480 1280x720")
    ap.add_argument("--sem-amostras", action="store_true",
                    help="não salvar imagens de amostra")
    args = ap.parse_args()

    if cv2 is None:
        sys.exit("OpenCV ausente. Instale com:  pip install opencv-python")

    cap = cv2.VideoCapture(args.device)
    if not cap.isOpened():
        sys.exit(f"Não abriu /dev/video{args.device}. "
                 "Rode ./tools/identificar_camera.sh para ver se a câmera enumerou.")

    destino = None
    if not args.sem_amostras:
        destino = Path("amostras-camera")
        destino.mkdir(exist_ok=True)

    print(f"\nCâmera: /dev/video{args.device}")
    print(f"Medindo {QUADROS_MEDIDOS} quadros por modo "
          f"(após {QUADROS_AQUECIMENTO} de aquecimento)\n")
    print(f"{'PEDIDO':>11}  {'ENTREGUE':>11}  {'FPS':>6}  {'FORMATO':>8}  OBSERVAÇÃO")
    print("-" * 68)

    resultados = []
    for largura, altura in args.modos:
        r = medir(cap, largura, altura, destino)
        if r is None:
            print(f"{largura:>5}x{altura:<5}  {'—':>11}  {'—':>6}  {'—':>8}  não suportado")
            continue

        notas = []
        if r["real"] != r["pedido"]:
            notas.append("resolução trocada silenciosamente")
        if r["fps"] < FPS_MINIMO_UTIL:
            notas.append(f"abaixo de {FPS_MINIMO_UTIL:.0f} fps")
        if r["perdidos"]:
            notas.append(f"{r['perdidos']} quadros perdidos")

        print(f"{r['pedido'][0]:>5}x{r['pedido'][1]:<5}  "
              f"{r['real'][0]:>5}x{r['real'][1]:<5}  "
              f"{r['fps']:>6.1f}  {r['fourcc']:>8}  "
              f"{'; '.join(notas) if notas else 'ok'}")
        resultados.append(r)

    cap.release()

    if not resultados:
        sys.exit("\nNenhum modo funcionou. Suspeite do cabo/emenda antes do módulo.")

    print()
    formatos = {r["fourcc"] for r in resultados}
    if "MJPG" in formatos:
        print("[+] MJPEG disponível — o módulo comprime a bordo. Boa notícia:")
        print("    libera banda USB e CPU, o que importa muito num SBC pequeno.")
    else:
        print(f"[!] Sem MJPEG (formatos vistos: {', '.join(sorted(formatos))}).")
        print("    Vídeo não comprimido custa banda e CPU. Planeje 640x480.")

    uteis = [r for r in resultados if r["fps"] >= FPS_MINIMO_UTIL]
    if uteis:
        melhor = max(uteis, key=lambda r: r["real"][0] * r["real"][1])
        largura, altura = melhor["real"]
        print(f"\n[+] Melhor modo utilizável: {largura}x{altura} @ {melhor['fps']:.1f} fps")
        print("    É este o número que entra na decisão de arquitetura — não a")
        print("    resolução máxima do módulo.")
    else:
        print(f"\n[!] Nenhum modo atingiu {FPS_MINIMO_UTIL:.0f} fps. Investigue antes")
        print("    de escolher plataforma: cabo, alimentação USB ou o próprio módulo.")

    if destino:
        print(f"\nAmostras salvas em ./{destino}/ — olhe a qualidade real da imagem")
        print("(nitidez, ruído, distorção da lente). Isso limita o que dá pra detectar.")


if __name__ == "__main__":
    main()
