#!/usr/bin/env python3
"""
Testes da lógica pura do pipeline: rastreador, PID, controle e saída.

Roda SEM câmera, SEM robô e SEM OpenCV — é exatamente por isso que esses
módulos foram mantidos livres de dependência de visão. Dá para ajustar ganho
e comportamento de perda de alvo sem montar nada na bancada.

O teste mais importante é o de malha fechada: ele simula que a câmera está
dentro do olho, ou seja, que mover o pescoço muda o próprio erro medido.
É esse acoplamento que faz um ganho mal escolhido oscilar no robô real.

    python3 testes/teste_logica.py      # sai com código != 0 se algo falhar
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from visao import Config, Rastreador, Rosto, Alvo, ControladorOlhar, PID, criar_saida
from visao.controle import Olhar

falhas = []
def check(nome, cond, extra=""):
    print(f"{'ok  ' if cond else 'FALHA'}  {nome}  {extra}")
    if not cond:
        falhas.append(nome)

W, H = 640, 480

# --- Rastreador ---
r = Rastreador("maior", 0.35, 12)
check("sem alvo no início", not r.tem_alvo)

grande = Rosto(300, 200, 120, 120)
pequeno = Rosto(50, 50, 40, 40)
a = r.atualizar([pequeno, grande], W, H)
check("escolhe o maior", abs(a.x - (360/640)) < 1e-9, f"x={a.x:.3f}")
check("primeira deteccao assume direto", abs(a.y - (260/480)) < 1e-9)
check("tamanho relativo", abs(a.tamanho - 120/480) < 1e-9)

# suavização: alvo salta para a esquerda, deve mover só ~35%
antes = a.x
a = r.atualizar([Rosto(0, 200, 120, 120)], W, H)
esperado = antes + 0.35 * ((60/640) - antes)
check("suaviza com EMA", abs(a.x - esperado) < 1e-9, f"{a.x:.4f} vs {esperado:.4f}")

# perda de alvo
for i in range(11):
    r.atualizar([], W, H)
check("sobrevive a 11 quadros sem deteccao", r.tem_alvo, f"({r.quadros_sem_deteccao})")
r.atualizar([], W, H)
check("perde no 12o quadro", not r.tem_alvo)

# critério central
rc = Rastreador("central", 1.0, 5)
ac = rc.atualizar([Rosto(0, 0, 200, 200), Rosto(300, 220, 60, 60)], W, H)
check("criterio central escolhe o mais centrado", abs(ac.x - 330/640) < 1e-9)

# critério estavel
re = Rastreador("estavel", 1.0, 5)
re.atualizar([Rosto(300, 200, 100, 100)], W, H)
ae = re.atualizar([Rosto(310, 205, 60, 60), Rosto(10, 10, 200, 200)], W, H)
check("criterio estavel gruda no anterior", abs(ae.x - 340/640) < 1e-9)

# validações
try:
    Rastreador("inexistente"); check("rejeita criterio invalido", False)
except ValueError:
    check("rejeita criterio invalido", True)
try:
    Rastreador("maior", suavizacao=0); check("rejeita suavizacao 0", False)
except ValueError:
    check("rejeita suavizacao 0", True)

# --- PID ---
p = PID(kp=10, ki=0, kd=0, zona_morta=0.05, saida_max=50)
check("zona morta zera saida", p.atualizar(0.04, 0.033) == 0.0)
check("fora da zona morta age", p.atualizar(0.5, 0.033) == 5.0)
check("satura em saida_max", PID(1000, 0, 0, saida_max=50).atualizar(1.0, 0.033) == 50.0)
check("dt<=0 nao explode", p.atualizar(0.5, 0.0) == 0.0)

# derivada sobre a medição: erro constante => sem contribuição derivativa
pd = PID(kp=0, ki=0, kd=5, saida_max=999)
pd.atualizar(0.5, 0.1)
check("erro constante => derivada nula", abs(pd.atualizar(0.5, 0.1)) < 1e-12)

# windup: integral limitada
pi = PID(kp=0, ki=10, kd=0, saida_max=20)
for _ in range(200):
    pi.atualizar(1.0, 0.1)
check("integral nao passa do teto", abs(pi.atualizar(1.0, 0.1)) <= 20.0 + 1e-9)

# --- Malha fechada: câmera dentro do olho ---
# A cabeça se move -> o erro medido muda. Meia-abertura de 30 graus.
def simular(theta_alvo, passos=400, dt=1/30, cfg=None):
    cfg = cfg or Config().controle
    c = ControladorOlhar(cfg)
    HALF_FOV = 30.0
    trajeto = []
    for _ in range(passos):
        erro = max(-1.0, min(1.0, (theta_alvo - c.olhar.pan) / HALF_FOV))
        alvo = Alvo(x=0.5 + erro / 2, y=0.5, tamanho=0.3)
        o = c.atualizar(alvo, dt)
        trajeto.append(o.pan)
    return trajeto

cfg = Config().controle
check("comeca centrado", ControladorOlhar(cfg).olhar.pan == cfg.pan_centro)

t = simular(115.0)
erro_final = abs(115.0 - t[-1])
check("converge no alvo", erro_final < cfg.zona_morta * 30 + 0.5,
      f"pan={t[-1]:.2f} erro={erro_final:.2f}")
check("sem oscilacao sustentada",
      max(t[-60:]) - min(t[-60:]) < 0.5, f"faixa={max(t[-60:])-min(t[-60:]):.3f}")
check("nao ultrapassa o limite mecanico", max(t) <= cfg.pan_max + 1e-9)

t2 = simular(200.0)  # alvo fora do alcance mecânico
check("satura no limite sem estourar", abs(t2[-1] - cfg.pan_max) < 1e-9, f"pan={t2[-1]:.1f}")

t3 = simular(70.0)
check("segue tambem para o outro lado", abs(70.0 - t3[-1]) < 2.0, f"pan={t3[-1]:.2f}")

# velocidade respeita o teto
maior_salto = max(abs(t[i+1]-t[i]) for i in range(len(t)-1))
check("respeita velocidade_max", maior_salto <= cfg.velocidade_max * (1/30) + 1e-9,
      f"salto={maior_salto:.3f} deg/quadro")

# --- Retorno ao centro ---
c = ControladorOlhar(cfg)
for _ in range(200):
    c.atualizar(Alvo(x=0.9, y=0.5, tamanho=0.3), 1/30)
desviado = c.olhar.pan
check("saiu do centro rastreando", desviado > cfg.pan_centro + 5, f"pan={desviado:.1f}")

for _ in range(int(cfg.retorno_ao_centro_s * 30) - 2):
    c.atualizar(None, 1/30)
check("segura a pose antes do timeout", abs(c.olhar.pan - desviado) < 1e-9)
check("marca nao-rastreando", not c.olhar.rastreando)

for _ in range(400):
    c.atualizar(None, 1/30)
check("volta ao centro depois do timeout", abs(c.olhar.pan - cfg.pan_centro) < 1e-9,
      f"pan={c.olhar.pan:.2f}")

# --- Saída ---
class Espia(type(criar_saida("nula"))):
    def __init__(self, **kw):
        super().__init__(**kw); self.linhas = []
    def _enviar(self, linha): self.linhas.append(linha)

s = Espia(taxa_max_hz=0, delta_minimo=1.0)  # 0 = sem limite de taxa
s.publicar(Olhar(90.0, 90.0, True))
check("primeiro envio inclui DET", s.linhas == ["DET:1", "OLHAR:90,90"], f"{s.linhas}")

s.linhas.clear()
s.publicar(Olhar(90.4, 90.0, True))
check("suprime variacao menor que delta_minimo", s.linhas == [], f"{s.linhas}")

s.publicar(Olhar(93.0, 90.0, True))
check("envia variacao relevante", s.linhas == ["OLHAR:93,90"], f"{s.linhas}")

# limitador de taxa: com 10 Hz, dois envios seguidos no mesmo instante não passam
lim = Espia(taxa_max_hz=10, delta_minimo=1.0)
lim.publicar(Olhar(90.0, 90.0, True))
lim.linhas.clear()
check("limita a taxa de envio", lim.publicar(Olhar(120.0, 90.0, True)) is False,
      f"{lim.linhas}")

s.linhas.clear()
s.publicar(Olhar(93.0, 90.0, False))
check("mudanca de estado sempre passa", s.linhas == ["DET:0", "OLHAR:93,90"], f"{s.linhas}")

try:
    criar_saida("http://x"); check("rejeita destino invalido", False)
except ValueError:
    check("rejeita destino invalido", True)
check("parse de udp com porta", criar_saida("udp://10.0.0.5:9000").destino == ("10.0.0.5", 9000))
check("parse de udp sem porta", criar_saida("udp://10.0.0.5").destino == ("10.0.0.5", 8266))

print()
if falhas:
    print(f"{len(falhas)} FALHA(S): {falhas}")
    sys.exit(1)
print("tudo passou")
