"""
Detectores de rosto, atrás de uma interface comum.

    yunet  Rede leve do OpenCV Zoo (~230 KB), embutida em ./modelos/. Pega
           rosto de perfil, rosto pequeno e aguenta luz ruim. Devolve também
           confiança e 5 marcos faciais. É o padrão.

    haar   Cascade de Viola-Jones. Mantido só como plano B — ver a nota de
           compatibilidade abaixo.

⚠️ COMPATIBILIDADE — leia antes de trocar de detector

O OpenCV 5.0 **removeu o `CascadeClassifier`** e o importador de modelos Caffe,
e o pacote não traz mais os XML de cascade. Ou seja: `--detector haar` só
funciona no OpenCV 4.x. Como `pip install opencv-python` hoje instala a 5.0, o
projeto usa `yunet`, que funciona nas duas — daí ele ser o padrão.

Trocar de detector não afeta nada acima desta camada: ambos devolvem
`list[Rosto]`.
"""

import os
from pathlib import Path

import cv2

from .config import ConfigDeteccao
from .rastreador import Rosto

RAIZ = Path(__file__).resolve().parent.parent


def _resolver(caminho: str) -> str:
    """Aceita caminho relativo à raiz do projeto, não ao diretório atual —
    assim o programa roda de qualquer lugar."""
    p = Path(caminho)
    return str(p if p.is_absolute() else RAIZ / p)


class DetectorRosto:
    def detectar(self, quadro) -> list[Rosto]:
        raise NotImplementedError

    @property
    def nome(self) -> str:
        return type(self).__name__


class DetectorYuNet(DetectorRosto):
    """Wrapper sobre cv2.FaceDetectorYN."""

    def __init__(self, cfg: ConfigDeteccao):
        if not hasattr(cv2, "FaceDetectorYN"):
            raise RuntimeError(
                f"este OpenCV ({cv2.__version__}) não tem FaceDetectorYN. "
                "Atualize:  pip install -U opencv-python"
            )

        self.cfg = cfg
        caminho = _resolver(cfg.modelo_yunet)
        if not os.path.exists(caminho):
            raise FileNotFoundError(
                f"modelo YuNet não encontrado em {caminho}\n"
                "Ele deveria vir junto com o repositório, em ./modelos/. "
                "Se sumiu, veja modelos/LEIAME.md para baixar de novo."
            )

        self._detector = cv2.FaceDetectorYN.create(
            caminho, "", (320, 320),
            cfg.confianca_min,   # score_threshold
            cfg.nms_limiar,      # nms_threshold
            5000,                # top_k
        )
        self._tamanho = None

    @property
    def nome(self) -> str:
        return "yunet"

    def detectar(self, quadro) -> list[Rosto]:
        altura, largura = quadro.shape[:2]

        # Obrigatório antes do primeiro detect, e sempre que o quadro mudar de
        # tamanho — sem isso a rede devolve caixas em escala errada.
        if self._tamanho != (largura, altura):
            self._detector.setInputSize((largura, altura))
            self._tamanho = (largura, altura)

        _, caixas = self._detector.detect(quadro)
        if caixas is None:
            return []  # None, não array vazio, quando não acha nada

        lado_min = altura * self.cfg.tamanho_min_rel
        rostos = []
        for linha in caixas:
            x, y, w, h = (int(v) for v in linha[:4])
            if h < lado_min:
                continue
            # A rede pode devolver caixa saindo do quadro; recortar evita
            # largura/altura negativas chegando ao rastreador.
            x, y = max(0, x), max(0, y)
            w, h = min(w, largura - x), min(h, altura - y)
            if w <= 0 or h <= 0:
                continue
            rostos.append(Rosto(x, y, w, h, float(linha[-1])))
        return rostos


class DetectorHaar(DetectorRosto):
    ARQUIVO = "haarcascade_frontalface_default.xml"

    def __init__(self, cfg: ConfigDeteccao):
        if not hasattr(cv2, "CascadeClassifier"):
            raise RuntimeError(
                f"o OpenCV {cv2.__version__} removeu o CascadeClassifier.\n"
                "Use --detector yunet (padrão e melhor), ou instale o OpenCV 4:\n"
                '  pip install "opencv-python>=4.8,<5"'
            )

        self.cfg = cfg
        caminho = os.path.join(cv2.data.haarcascades, self.ARQUIVO)
        if not os.path.exists(caminho):
            raise FileNotFoundError(
                f"cascade não encontrado em {caminho}.\n"
                "Este pacote do OpenCV não traz os XML. Use --detector yunet."
            )
        self._cascade = cv2.CascadeClassifier(caminho)
        if self._cascade.empty():
            raise RuntimeError(f"cascade em {caminho} não carregou.")

    @property
    def nome(self) -> str:
        return "haar"

    def detectar(self, quadro) -> list[Rosto]:
        cinza = cv2.cvtColor(quadro, cv2.COLOR_BGR2GRAY)
        # Equalizar ajuda em luz irregular — o caso de um evento, com holofote
        # de um lado e sombra do outro.
        cinza = cv2.equalizeHist(cinza)

        lado_min = int(quadro.shape[0] * self.cfg.tamanho_min_rel)
        caixas = self._cascade.detectMultiScale(
            cinza,
            scaleFactor=self.cfg.escala,
            minNeighbors=self.cfg.vizinhos,
            minSize=(lado_min, lado_min),
        )
        return [Rosto(int(x), int(y), int(w), int(h)) for x, y, w, h in caixas]


def criar_detector(cfg: ConfigDeteccao) -> DetectorRosto:
    if cfg.detector == "yunet":
        return DetectorYuNet(cfg)
    if cfg.detector == "haar":
        return DetectorHaar(cfg)
    raise ValueError(f"detector desconhecido: {cfg.detector!r} (use yunet ou haar)")
