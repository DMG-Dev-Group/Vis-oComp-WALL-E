"""
Transporte dos comandos de olhar para fora do processo de visão.

Hoje o pipeline roda no PC com a câmera plugada direto no USB, e a saída é só
console. Amanhã ela vai para o robô. Por isso o transporte é uma interface
trocável: quando a ponte de rede existir, nada acima desta camada muda.

O formato segue o protocolo texto `CHAVE:VALOR\\n` já definido no handoff
(seção 6), estendido com as mensagens da visão:

    OLHAR:92,78     ângulos de pan/tilt do pescoço, em graus
    DET:1           1 = rastreando alguém, 0 = alvo perdido

Caminho previsto:  PC/SBC --UDP--> ESP32 (painel) --UART--> Arduino Uno
"""

import socket
import sys
import time
from typing import Optional

from .controle import Olhar


class Saida:
    """Interface comum. Subclasses só implementam `_enviar`."""

    def __init__(self, taxa_max_hz: float = 30.0, delta_minimo: float = 1.0):
        self.intervalo_min = 1.0 / taxa_max_hz if taxa_max_hz > 0 else 0.0
        self.delta_minimo = delta_minimo
        """Graus. Não vale gastar banda (nem acordar o servo) por variação
        menor que a resolução prática de um servo hobby."""

        self._ultimo_envio = 0.0
        self._ultimo: Optional[tuple[int, int, bool]] = None

    def _enviar(self, linha: str) -> None:
        raise NotImplementedError

    def _vale_enviar(self, pan: int, tilt: int, rastreando: bool,
                     agora: float) -> bool:
        if self._ultimo is None:
            return True
        if rastreando != self._ultimo[2]:
            return True  # mudança de estado sempre passa
        if agora - self._ultimo_envio < self.intervalo_min:
            return False
        return (abs(pan - self._ultimo[0]) >= self.delta_minimo
                or abs(tilt - self._ultimo[1]) >= self.delta_minimo)

    def publicar(self, olhar: Olhar) -> bool:
        """Envia o comando se houver o que dizer. Devolve True se enviou."""
        pan, tilt = olhar.arredondado()
        agora = time.monotonic()

        if not self._vale_enviar(pan, tilt, olhar.rastreando, agora):
            return False

        if self._ultimo is None or olhar.rastreando != self._ultimo[2]:
            self._enviar(f"DET:{1 if olhar.rastreando else 0}")

        self._enviar(f"OLHAR:{pan},{tilt}")
        self._ultimo = (pan, tilt, olhar.rastreando)
        self._ultimo_envio = agora
        return True

    def fechar(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()


class SaidaNula(Saida):
    """Descarta tudo. Útil para medir o custo real do pipeline sem I/O."""

    def _enviar(self, linha: str) -> None:
        pass


class SaidaConsole(Saida):
    """Imprime no stderr, para não sujar um stdout que possa estar em pipe."""

    def _enviar(self, linha: str) -> None:
        print(linha, file=sys.stderr, flush=True)


class SaidaUDP(Saida):
    """Datagramas para o ESP32 do painel, que repassa ao Uno pela UART.

    UDP e não TCP de propósito: comando de pose é estado, não evento. Se um
    pacote se perde, o próximo já traz a posição correta — retransmitir um
    ângulo velho seria pior do que descartá-lo.
    """

    def __init__(self, host: str, porta: int = 8266, **kwargs):
        super().__init__(**kwargs)
        self.destino = (host, porta)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setblocking(False)

    def _enviar(self, linha: str) -> None:
        try:
            self._sock.sendto((linha + "\n").encode("ascii"), self.destino)
        except OSError:
            # Rede fora não pode derrubar o laço de visão. O robô continua
            # enxergando; só não consegue mexer o pescoço.
            pass

    def fechar(self) -> None:
        self._sock.close()


def criar_saida(destino: str, **kwargs) -> Saida:
    """Fábrica a partir de string de linha de comando.

    "console"          -> stderr
    "nula"             -> descarta
    "udp://IP[:porta]" -> ESP32
    """
    if destino in ("console", "-"):
        return SaidaConsole(**kwargs)
    if destino in ("nula", "none", ""):
        return SaidaNula(**kwargs)
    if destino.startswith("udp://"):
        endereco = destino[len("udp://"):]
        host, _, porta = endereco.partition(":")
        if not host:
            raise ValueError("udp:// sem host")
        return SaidaUDP(host, int(porta) if porta else 8266, **kwargs)
    raise ValueError(f"destino de saída desconhecido: {destino!r}")
