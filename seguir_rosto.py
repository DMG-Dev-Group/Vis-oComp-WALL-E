#!/usr/bin/env python3
"""
WALL-E — rastreamento de rosto com a câmera do olho.

Etapa 1 do projeto de visão: rodar no PC, com a câmera USB do olho plugada
direto. O robô não precisa estar ligado. O programa já calcula os ângulos de
pescoço que o robô usaria — e por ora só imprime, em vez de mover servo.

Quando a ponte de rede existir, o mesmo comando passa a controlar o robô de
verdade trocando apenas `--saida`:

    python3 seguir_rosto.py                          # visualizar e calibrar
    python3 seguir_rosto.py --saida udp://192.168.0.50   # comandar o robô
    python3 seguir_rosto.py --sem-preview --saida nula   # medir desempenho

Teclas na janela de preview:
    q / ESC   sair
    r         recentrar a cabeça e zerar o controle
    e         alternar entre os critérios de escolha de alvo
    s         salvar o quadro atual
"""

import argparse
import sys
import time
from collections import deque
from pathlib import Path

try:
    import cv2
except ImportError:
    cv2 = None

from visao.config import Config
from visao.controle import ControladorOlhar
from visao.rastreador import Rastreador
from visao.saida import criar_saida

# Cores em BGR.
VERDE = (120, 220, 120)
CINZA = (150, 150, 150)
AMBAR = (60, 190, 235)
VERMELHO = (60, 60, 220)
PRETO = (0, 0, 0)

FONTE = 0  # cv2.FONT_HERSHEY_SIMPLEX
CRITERIOS = ("maior", "central", "estavel")


def montar_config(args) -> Config:
    cfg = Config()
    cfg.camera.indice = args.device
    cfg.camera.largura, cfg.camera.altura = args.largura, args.altura
    if args.sem_mjpeg:
        cfg.camera.fourcc = ""
    cfg.deteccao.detector = args.detector
    cfg.deteccao.intervalo = args.intervalo
    cfg.rastreio.criterio = args.criterio
    if args.kp is not None:
        cfg.controle.kp = args.kp
    if args.kd is not None:
        cfg.controle.kd = args.kd
    return cfg


def texto(img, msg, pos, cor=VERDE, escala=0.5):
    """Escreve com contorno preto, para permanecer legível sobre qualquer fundo."""
    cv2.putText(img, msg, pos, FONTE, escala, PRETO, 3, cv2.LINE_AA)
    cv2.putText(img, msg, pos, FONTE, escala, cor, 1, cv2.LINE_AA)


def desenhar(quadro, rostos, rastreador, olhar, cfg, fps, detector_nome):
    altura, largura = quadro.shape[:2]
    cx, cy = largura // 2, altura // 2

    # Zona morta: dentro dela o controle não age. Ver isso desenhado é o que
    # torna a calibração intuitiva.
    raio = int(cfg.controle.zona_morta * largura / 2)
    cv2.line(quadro, (cx - 12, cy), (cx + 12, cy), CINZA, 1)
    cv2.line(quadro, (cx, cy - 12), (cx, cy + 12), CINZA, 1)
    cv2.circle(quadro, (cx, cy), raio, CINZA, 1)

    alvo = rastreador.alvo
    ax = ay = None
    if alvo is not None:
        ax, ay = int(alvo.x * largura), int(alvo.y * altura)

    for rosto in rostos:
        rx, ry = rosto.centro
        principal = (ax is not None
                     and abs(rx - ax) < rosto.largura
                     and abs(ry - ay) < rosto.altura)
        cor = VERDE if principal else CINZA
        cv2.rectangle(quadro, (rosto.x, rosto.y),
                      (rosto.x + rosto.largura, rosto.y + rosto.altura),
                      cor, 2 if principal else 1)
        if rosto.confianca < 1.0:
            texto(quadro, f"{rosto.confianca:.2f}",
                  (rosto.x, rosto.y - 6), cor, 0.4)

    if alvo is not None:
        cor = AMBAR if olhar.rastreando else VERMELHO
        cv2.circle(quadro, (ax, ay), 5, cor, -1)
        cv2.line(quadro, (cx, cy), (ax, ay), cor, 1)

    estado = "RASTREANDO" if olhar.rastreando else (
        "ALVO PERDIDO" if alvo is None else "SEM DETECCAO")
    cor_estado = VERDE if olhar.rastreando else VERMELHO

    barra = altura - 46
    cv2.rectangle(quadro, (0, barra), (largura, altura), PRETO, -1)
    texto(quadro, f"{fps:5.1f} fps  |  {detector_nome}  |  "
                  f"{len(rostos)} rosto(s)  |  alvo: {cfg.rastreio.criterio}",
          (8, barra + 17), CINZA, 0.45)
    pan, tilt = olhar.arredondado()
    texto(quadro, f"PAN {pan:3d}  TILT {tilt:3d}   {estado}",
          (8, barra + 36), cor_estado, 0.5)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", type=int, default=0,
                    help="índice de /dev/videoN (padrão: 0)")
    ap.add_argument("--largura", type=int, default=640)
    ap.add_argument("--altura", type=int, default=480)
    ap.add_argument("--sem-mjpeg", action="store_true",
                    help="não pedir MJPEG (use se a imagem sair corrompida)")
    ap.add_argument("--detector", choices=("yunet", "haar"), default="yunet",
                    help="yunet (padrão, OpenCV 4.8+ e 5.x) | haar (só 4.x)")
    ap.add_argument("--intervalo", type=int, default=1,
                    help="detectar a cada N quadros (padrão: 1)")
    ap.add_argument("--criterio", choices=CRITERIOS, default="maior",
                    help="como escolher o alvo entre vários rostos")
    ap.add_argument("--saida", default="console",
                    help="console | nula | udp://IP[:porta]  (padrão: console)")
    ap.add_argument("--sem-preview", action="store_true",
                    help="sem janela — para rodar via SSH ou medir desempenho")
    ap.add_argument("--kp", type=float, help="sobrescreve o ganho proporcional")
    ap.add_argument("--kd", type=float, help="sobrescreve o ganho derivativo")
    args = ap.parse_args()

    if cv2 is None:
        sys.exit("OpenCV ausente. Instale com:  pip install opencv-python")

    cfg = montar_config(args)

    # Importado aqui para que --help funcione sem OpenCV instalado.
    from visao.camera import Camera, CameraIndisponivel
    from visao.deteccao import criar_detector

    try:
        detector = criar_detector(cfg.deteccao)
    except (FileNotFoundError, RuntimeError, ValueError) as erro:
        sys.exit(f"\n{erro}\n")

    rastreador = Rastreador(cfg.rastreio.criterio, cfg.rastreio.suavizacao,
                            cfg.rastreio.quadros_ate_perder)
    controlador = ControladorOlhar(cfg.controle)

    try:
        camera = Camera(cfg.camera).abrir()
    except CameraIndisponivel as erro:
        sys.exit(f"\n{erro}\n")

    print(f"câmera /dev/video{cfg.camera.indice} em {camera.modo_real}"
          f"{'' if camera.modo_foi_aceito else '  (!) modo pedido foi trocado'}",
          file=sys.stderr)
    print(f"detector: {detector.nome}   saída: {args.saida}\n", file=sys.stderr)

    mostrar = not args.sem_preview
    janela = "WALL-E — visao"
    fps_recentes = deque(maxlen=30)
    rostos = []
    n_quadro = 0
    t_anterior = time.monotonic()
    criterio_atual = CRITERIOS.index(cfg.rastreio.criterio)

    with camera, criar_saida(args.saida) as saida:
        try:
            while True:
                quadro = camera.ler()
                if quadro is None:
                    print("quadro perdido; a câmera caiu?", file=sys.stderr)
                    break

                agora = time.monotonic()
                dt = agora - t_anterior
                t_anterior = agora
                if dt > 0:
                    fps_recentes.append(1.0 / dt)

                if n_quadro % cfg.deteccao.intervalo == 0:
                    rostos = detector.detectar(quadro)
                n_quadro += 1

                alvo = rastreador.atualizar(rostos, camera.largura, camera.altura)
                olhar = controlador.atualizar(alvo, dt)
                saida.publicar(olhar)

                if not mostrar:
                    continue

                fps = sum(fps_recentes) / len(fps_recentes) if fps_recentes else 0.0
                desenhar(quadro, rostos, rastreador, olhar, cfg, fps, detector.nome)

                try:
                    cv2.imshow(janela, quadro)
                except cv2.error:
                    print("sem suporte a janela; seguindo em modo headless",
                          file=sys.stderr)
                    mostrar = False
                    continue

                tecla = cv2.waitKey(1) & 0xFF
                if tecla in (ord("q"), 27):
                    break
                if tecla == ord("r"):
                    rastreador.reiniciar()
                    controlador.reiniciar()
                if tecla == ord("e"):
                    criterio_atual = (criterio_atual + 1) % len(CRITERIOS)
                    cfg.rastreio.criterio = CRITERIOS[criterio_atual]
                    rastreador.criterio = cfg.rastreio.criterio
                if tecla == ord("s"):
                    nome = Path(f"quadro_{int(time.time())}.png")
                    cv2.imwrite(str(nome), quadro)
                    print(f"salvo: {nome}", file=sys.stderr)
        except KeyboardInterrupt:
            pass
        finally:
            if mostrar:
                cv2.destroyAllWindows()

    if fps_recentes:
        print(f"\nmédia final: {sum(fps_recentes) / len(fps_recentes):.1f} fps",
              file=sys.stderr)


if __name__ == "__main__":
    main()
