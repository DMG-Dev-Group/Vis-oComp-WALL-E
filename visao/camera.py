"""Captura da câmera USB do olho, via V4L2/UVC."""

import cv2

from .config import ConfigCamera


class CameraIndisponivel(RuntimeError):
    pass


class Camera:
    """Wrapper fino sobre cv2.VideoCapture, com o que sempre falta:
    configuração de modo verificada, buffer curto e mensagem de erro útil."""

    def __init__(self, cfg: ConfigCamera):
        self.cfg = cfg
        self._cap = None
        self.largura = 0
        self.altura = 0

    def abrir(self) -> "Camera":
        if self._cap is not None:
            return self  # idempotente: abrir() + `with camera` não pode vazar handle

        cap = cv2.VideoCapture(self.cfg.indice)
        if not cap.isOpened():
            raise CameraIndisponivel(
                f"não abriu /dev/video{self.cfg.indice}.\n"
                "  - a câmera enumerou?  ./tools/identificar_camera.sh\n"
                "  - índice certo? webcam integrada costuma ocupar o 0\n"
                "  - se não aparece nada, suspeite da emenda do cabo USB"
            )

        if self.cfg.fourcc:
            cap.set(cv2.CAP_PROP_FOURCC,
                    cv2.VideoWriter_fourcc(*self.cfg.fourcc))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg.largura)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg.altura)
        if self.cfg.buffer_minimo:
            # Nem todo driver respeita, mas quando respeita elimina o atraso
            # acumulado que faz o controle parecer mal sintonizado.
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        ok, quadro = cap.read()
        if not ok or quadro is None:
            cap.release()
            raise CameraIndisponivel(
                f"/dev/video{self.cfg.indice} abriu mas não entregou quadro. "
                "Outro programa pode estar usando a câmera."
            )

        self._cap = cap
        self.altura, self.largura = quadro.shape[:2]
        return self

    @property
    def modo_real(self) -> str:
        return f"{self.largura}x{self.altura}"

    @property
    def modo_foi_aceito(self) -> bool:
        """Módulos baratos aceitam o pedido sem erro e entregam outra coisa."""
        return (self.largura, self.altura) == (self.cfg.largura, self.cfg.altura)

    def ler(self):
        """Devolve o quadro, ou None se a captura falhou."""
        if self._cap is None:
            raise RuntimeError("Camera.abrir() não foi chamado")
        ok, quadro = self._cap.read()
        return quadro if ok else None

    def fechar(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "Camera":
        return self.abrir()

    def __exit__(self, *_) -> None:
        self.fechar()
