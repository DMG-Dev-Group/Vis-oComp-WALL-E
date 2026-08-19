"""
Pipeline de visão computacional do WALL-E.

Camadas, de baixo para cima:

    camera      captura da câmera USB do olho
    deteccao    detectores de rosto (haar / dnn) -> list[Rosto]
    rastreador  escolhe e suaviza um alvo -> Alvo (coordenadas normalizadas)
    controle    servovisão: erro na imagem -> ângulos de pan/tilt
    saida       transporte dos comandos (console hoje, UDP para o robô depois)

`rastreador`, `controle`, `saida` e `config` não importam OpenCV — de propósito:
a lógica de controle é testável sem câmera e sem robô.
"""

from .config import (Config, ConfigCamera, ConfigControle, ConfigDeteccao,
                     ConfigRastreio)
from .controle import PID, ControladorOlhar, Olhar
from .rastreador import Alvo, Rastreador, Rosto
from .saida import Saida, SaidaConsole, SaidaNula, SaidaUDP, criar_saida

__all__ = [
    "Config", "ConfigCamera", "ConfigControle", "ConfigDeteccao", "ConfigRastreio",
    "PID", "ControladorOlhar", "Olhar",
    "Alvo", "Rastreador", "Rosto",
    "Saida", "SaidaConsole", "SaidaNula", "SaidaUDP", "criar_saida",
]
