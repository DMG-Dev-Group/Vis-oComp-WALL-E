"""
Malha de controle do olhar: erro na imagem -> ângulos de pan/tilt do pescoço.

Servovisão clássica, com uma particularidade deste robô: a câmera está DENTRO
do olho, então mover o pescoço muda o próprio erro medido. A planta é um
integrador — e é por isso que a saída do PID aqui é velocidade angular, não
posição. Ver a nota em `ConfigControle`.

Módulo puro (sem OpenCV), para poder ser testado sem câmera.
"""

from dataclasses import dataclass
from typing import Optional

from .config import ConfigControle
from .rastreador import Alvo


def _limitar(valor: float, minimo: float, maximo: float) -> float:
    return max(minimo, min(maximo, valor))


class PID:
    """PID de uma dimensão, com zona morta e proteção de windup.

    A derivada é calculada sobre a MEDIÇÃO, não sobre o erro. Isso evita o
    "chute derivativo": quando o alvo salta (troca de pessoa, falso positivo),
    a derivada do erro dispara e o servo dá um solavanco. Sobre a medição, não.
    """

    def __init__(self, kp: float, ki: float, kd: float,
                 zona_morta: float = 0.0, saida_max: float = float("inf")):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.zona_morta = zona_morta
        self.saida_max = saida_max
        self.reiniciar()

    def reiniciar(self) -> None:
        self._integral = 0.0
        self._medicao_anterior: Optional[float] = None

    def atualizar(self, erro: float, dt: float) -> float:
        if dt <= 0.0:
            return 0.0

        if abs(erro) < self.zona_morta:
            # Dentro da zona morta o controle desliga, mas o estado é mantido:
            # zerar aqui provocaria solavanco ao sair dela.
            self._medicao_anterior = -erro
            return 0.0

        # Erro = referência(0) - medição, logo medição = -erro.
        medicao = -erro

        p = self.kp * erro

        self._integral += erro * dt
        if self.ki != 0.0:
            limite = self.saida_max / self.ki
            self._integral = _limitar(self._integral, -limite, limite)
        i = self.ki * self._integral

        if self._medicao_anterior is None:
            d = 0.0
        else:
            d = -self.kd * (medicao - self._medicao_anterior) / dt
        self._medicao_anterior = medicao

        return _limitar(p + i + d, -self.saida_max, self.saida_max)


@dataclass(frozen=True)
class Olhar:
    """Comando de pose da cabeça, em graus de servo."""

    pan: float
    tilt: float
    rastreando: bool

    def arredondado(self) -> tuple[int, int]:
        return round(self.pan), round(self.tilt)


class ControladorOlhar:
    """Converte a posição do alvo na imagem em ângulos de pan/tilt."""

    def __init__(self, cfg: ConfigControle):
        self.cfg = cfg
        self._pan = cfg.pan_centro
        self._tilt = cfg.tilt_centro
        self._tempo_sem_alvo = 0.0

        comum = dict(zona_morta=cfg.zona_morta, saida_max=cfg.velocidade_max)
        self._pid_pan = PID(cfg.kp, cfg.ki, cfg.kd, **comum)
        self._pid_tilt = PID(cfg.kp, cfg.ki, cfg.kd, **comum)

    @property
    def olhar(self) -> Olhar:
        return Olhar(self._pan, self._tilt, self._tempo_sem_alvo == 0.0)

    def reiniciar(self) -> None:
        self._pan = self.cfg.pan_centro
        self._tilt = self.cfg.tilt_centro
        self._tempo_sem_alvo = 0.0
        self._pid_pan.reiniciar()
        self._pid_tilt.reiniciar()

    def _voltar_ao_centro(self, dt: float) -> None:
        """Retorno lento ao repouso. Sem isso o robô congela olhando torto
        quando perde a pessoa, o que mata a ilusão de que ele está vivo."""
        passo = self.cfg.velocidade_retorno * dt
        for atributo, centro in (("_pan", self.cfg.pan_centro),
                                 ("_tilt", self.cfg.tilt_centro)):
            atual = getattr(self, atributo)
            delta = centro - atual
            if abs(delta) <= passo:
                setattr(self, atributo, centro)
            else:
                setattr(self, atributo, atual + passo * (1 if delta > 0 else -1))

    def atualizar(self, alvo: Optional[Alvo], dt: float) -> Olhar:
        cfg = self.cfg

        if alvo is None:
            self._tempo_sem_alvo += dt
            self._pid_pan.reiniciar()
            self._pid_tilt.reiniciar()
            if self._tempo_sem_alvo >= cfg.retorno_ao_centro_s:
                self._voltar_ao_centro(dt)
            return Olhar(self._pan, self._tilt, rastreando=False)

        self._tempo_sem_alvo = 0.0
        erro_x, erro_y = alvo.erro

        # Erro positivo em x = rosto à direita do centro da imagem.
        # O sinal final depende da montagem da corneta do servo — daí os
        # inversores na config, em vez de trocar o sinal do ganho.
        vel_pan = self._pid_pan.atualizar(erro_x, dt)
        vel_tilt = self._pid_tilt.atualizar(erro_y, dt)

        if cfg.inverter_pan:
            vel_pan = -vel_pan
        if cfg.inverter_tilt:
            vel_tilt = -vel_tilt

        self._pan = _limitar(self._pan + vel_pan * dt, cfg.pan_min, cfg.pan_max)
        self._tilt = _limitar(self._tilt + vel_tilt * dt, cfg.tilt_min, cfg.tilt_max)

        return Olhar(self._pan, self._tilt, rastreando=True)
