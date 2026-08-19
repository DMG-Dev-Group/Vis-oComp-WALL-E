"""
Escolha e suavização do alvo.

Fica entre o detector (que só diz "há rostos nestas caixas, neste quadro") e o
controle (que quer um alvo único, estável e contínuo no tempo).

Sem esta camada o pescoço fica trocando de pessoa a cada quadro e vibrando em
cima do ruído do detector. Módulo puro — não importa OpenCV, o que o mantém
testável sem câmera.
"""

from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(frozen=True)
class Rosto:
    """Uma detecção, em coordenadas de pixel do quadro."""

    x: int
    y: int
    largura: int
    altura: int
    confianca: float = 1.0

    @property
    def centro(self) -> tuple[float, float]:
        return self.x + self.largura / 2, self.y + self.altura / 2

    @property
    def area(self) -> int:
        return self.largura * self.altura


@dataclass(frozen=True)
class Alvo:
    """Alvo suavizado, em coordenadas NORMALIZADAS do quadro.

    x, y variam de 0 a 1 (canto superior esquerdo -> inferior direito).
    Normalizar aqui isola o controle da resolução: trocar 640x480 por 1280x720
    não exige recalibrar nenhum ganho.
    """

    x: float
    y: float
    tamanho: float
    """Altura do rosto como fração da altura do quadro. Proxy de distância."""

    @property
    def erro(self) -> tuple[float, float]:
        """Deslocamento em relação ao centro do quadro, em ±1."""
        return (self.x - 0.5) * 2.0, (self.y - 0.5) * 2.0


def _distancia2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


class Rastreador:
    """Mantém um alvo estável a partir de detecções ruidosas."""

    def __init__(self, criterio: str = "maior", suavizacao: float = 0.35,
                 quadros_ate_perder: int = 12):
        if not 0.0 < suavizacao <= 1.0:
            raise ValueError("suavizacao deve estar em (0, 1]")
        if criterio not in ("maior", "central", "estavel"):
            raise ValueError(f"critério desconhecido: {criterio!r}")

        self.criterio = criterio
        self.suavizacao = suavizacao
        self.quadros_ate_perder = quadros_ate_perder

        self._alvo: Optional[Alvo] = None
        self._sem_deteccao = 0

    @property
    def alvo(self) -> Optional[Alvo]:
        """Alvo atual, ou None se perdido. Sobrevive a falhas curtas do
        detector — é isso que evita o pescoço travar a cada piscada."""
        return self._alvo

    @property
    def tem_alvo(self) -> bool:
        return self._alvo is not None

    @property
    def quadros_sem_deteccao(self) -> int:
        return self._sem_deteccao

    def reiniciar(self) -> None:
        self._alvo = None
        self._sem_deteccao = 0

    def _escolher(self, rostos: Sequence[Rosto],
                  largura: int, altura: int) -> Rosto:
        if len(rostos) == 1:
            return rostos[0]

        if self.criterio == "maior":
            return max(rostos, key=lambda r: r.area)

        if self.criterio == "central":
            centro = (largura / 2, altura / 2)
            return min(rostos, key=lambda r: _distancia2(r.centro, centro))

        # "estavel": continua no alvo anterior enquanto ele existir
        if self._alvo is None:
            return max(rostos, key=lambda r: r.area)
        anterior = (self._alvo.x * largura, self._alvo.y * altura)
        return min(rostos, key=lambda r: _distancia2(r.centro, anterior))

    def atualizar(self, rostos: Sequence[Rosto],
                  largura: int, altura: int) -> Optional[Alvo]:
        """Processa as detecções de um quadro e devolve o alvo suavizado."""
        if not rostos:
            self._sem_deteccao += 1
            if self._sem_deteccao >= self.quadros_ate_perder:
                self._alvo = None
            return self._alvo

        self._sem_deteccao = 0

        escolhido = self._escolher(rostos, largura, altura)
        cx, cy = escolhido.centro
        bruto = Alvo(x=cx / largura, y=cy / altura,
                     tamanho=escolhido.altura / altura)

        if self._alvo is None:
            # Primeira detecção: assume direto. Suavizar a partir do centro
            # faria a cabeça "deslizar" até o alvo em vez de olhar para ele.
            self._alvo = bruto
        else:
            a = self.suavizacao
            self._alvo = Alvo(
                x=self._alvo.x + a * (bruto.x - self._alvo.x),
                y=self._alvo.y + a * (bruto.y - self._alvo.y),
                tamanho=self._alvo.tamanho + a * (bruto.tamanho - self._alvo.tamanho),
            )

        return self._alvo
