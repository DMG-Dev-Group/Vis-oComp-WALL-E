#!/usr/bin/env python3
"""
Testes de integração da camada de detecção. Precisam do OpenCV, mas NÃO de
câmera — os quadros são sintéticos.

O objetivo aqui não é medir qualidade de detecção (isso só se afere com rosto
de verdade na frente da câmera), e sim garantir a fiação: que o detector
carrega, que devolve `Rosto` bem-formado, e que o caso "não achei ninguém"
percorre o pipeline inteiro sem estourar. Esse último é o que mais quebra na
prática — o YuNet devolve None, não lista vazia.

    python3 testes/teste_deteccao.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import cv2
    import numpy as np
except ImportError:
    sys.exit("OpenCV/numpy ausentes — instale com: pip install -r requirements.txt")

from visao import Config, ControladorOlhar, Rastreador, Rosto, criar_saida
from visao.deteccao import criar_detector

falhas = []
def check(nome, cond, extra=""):
    print(f"{'ok  ' if cond else 'FALHA'}  {nome}  {extra}")
    if not cond:
        falhas.append(nome)

print(f"OpenCV {cv2.__version__}\n")

cfg = Config()
detector = criar_detector(cfg.deteccao)
check("detector padrao carrega", detector.nome == "yunet", detector.nome)

# Ruído: não há rosto. O caminho "nada detectado" é o que costuma quebrar.
ruido = (np.random.RandomState(0).rand(480, 640, 3) * 255).astype("uint8")
rostos = detector.detectar(ruido)
check("sem rosto devolve lista (nao None)", isinstance(rostos, list), f"{type(rostos).__name__}")

# Cinza liso, outro tamanho de quadro: exercita o setInputSize.
liso = np.full((240, 320, 3), 127, dtype="uint8")
r2 = detector.detectar(liso)
check("aceita troca de resolucao", isinstance(r2, list))
r3 = detector.detectar(ruido)
check("volta a resolucao anterior", isinstance(r3, list))

# Todo Rosto devolvido precisa estar dentro do quadro.
def dentro(rs, largura, altura):
    return all(0 <= r.x and 0 <= r.y and r.largura > 0 and r.altura > 0
               and r.x + r.largura <= largura and r.y + r.altura <= altura
               for r in rs)
check("caixas dentro do quadro", dentro(rostos, 640, 480) and dentro(r2, 320, 240))

# Pipeline completo com o quadro vazio: nao pode levantar excecao.
rastreador = Rastreador(cfg.rastreio.criterio, cfg.rastreio.suavizacao,
                        cfg.rastreio.quadros_ate_perder)
controlador = ControladorOlhar(cfg.controle)
saida = criar_saida("nula")
try:
    for _ in range(30):
        rs = detector.detectar(ruido)
        alvo = rastreador.atualizar(rs, 640, 480)
        olhar = controlador.atualizar(alvo, 1 / 30)
        saida.publicar(olhar)
    check("pipeline sobrevive a 30 quadros sem rosto", True,
          f"pan={olhar.pan:.0f} tilt={olhar.tilt:.0f}")
except Exception as e:
    check("pipeline sobrevive a 30 quadros sem rosto", False, repr(e))

check("sem alvo => nao rastreando", not olhar.rastreando)

# Injeta uma detecção sintética e confirma que o controle reage.
rastreador.reiniciar(); controlador.reiniciar()
pan_inicial = controlador.olhar.pan
for _ in range(60):
    alvo = rastreador.atualizar([Rosto(500, 200, 100, 100)], 640, 480)
    olhar = controlador.atualizar(alvo, 1 / 30)
check("rosto a direita move o pan", olhar.pan > pan_inicial,
      f"{pan_inicial:.0f} -> {olhar.pan:.1f}")
check("marca rastreando", olhar.rastreando)

# Detector inexistente deve falhar de forma clara.
try:
    cfg2 = Config(); cfg2.deteccao.detector = "inexistente"
    criar_detector(cfg2.deteccao)
    check("rejeita detector invalido", False)
except ValueError:
    check("rejeita detector invalido", True)

# Haar: no OpenCV 5 deve dar erro explicativo, não AttributeError.
cfg3 = Config(); cfg3.deteccao.detector = "haar"
try:
    d = criar_detector(cfg3.deteccao)
    check("haar disponivel neste OpenCV", d.nome == "haar")
except (RuntimeError, FileNotFoundError) as e:
    check("haar indisponivel avisa com clareza",
          "yunet" in str(e).lower() or "opencv" in str(e).lower())
except AttributeError as e:
    check("haar indisponivel avisa com clareza", False, f"AttributeError cru: {e}")

print()
if falhas:
    print(f"{len(falhas)} FALHA(S): {falhas}")
    sys.exit(1)
print("tudo passou")
