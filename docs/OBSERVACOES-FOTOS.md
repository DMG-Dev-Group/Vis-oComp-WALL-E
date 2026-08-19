# Observações por inspeção fotográfica

Registro do que as fotos do interior do robô permitem **confirmar**, **refinar**
ou **derrubar** em relação ao `HANDOFF-HARDWARE.md`.

Regra: nada aqui substitui multímetro. Itens marcados ⚠️ continuam não medidos.

**Data da inspeção:** 19/08/2026
**Fotos analisadas:** compartimento eletrônico (geral e closes), PCA9685, Motor
Shield, bucks, cabeça/pescoço, articulação do braço, interior do olho, conector
do cabo da câmera.

---

## 0. A CÂMERA — pergunta central RESOLVIDA

O handoff deixava o item mais importante em aberto (seções 2.5 e 9.1):
*"aparente módulo de câmera no olho direito — identificar antes de tudo"*.

As fotos resolvem:

### 0.1 É uma câmera USB

O cabo do módulo termina em um **conector USB-A macho**, solto, atualmente
**não conectado a nada**. Isso muda tudo, e o efeito é de eliminação:

| Plataforma | Viável? | Motivo |
|---|---|---|
| Arduino Uno | ❌ | Sem USB host. E 2 KB de SRAM. |
| ESP32 do painel | ❌ | ESP32 clássico **não tem USB host** — só device. Não enumera uma webcam. |
| ESP32-S2/S3 | ❌ na prática | Têm USB OTG, mas host UVC é frágil e sem RAM para o frame. |
| **SBC Linux (Raspberry Pi & cia.)** | ✅ | UVC é driver de kernel. Plug and play via V4L2. |
| PC remoto direto | ❌ | USB não atravessa WiFi. Precisaria de cabo até o robô. |

> **Conclusão que não depende do objetivo de CV:** o projeto **exige um
> computador Linux embarcado**. Não é preferência de arquitetura, é consequência
> do conector. A única questão em aberto é *qual* SBC e *onde* ele cabe.

Efeito colateral bom: isso valida o ativo reaproveitável da seção 9.2 do
handoff. O codebase Python/OpenCV/RPi da LARP transfere direto, sem adaptação
de camada de captura — uma câmera UVC é `cv2.VideoCapture(0)` e acabou.

### 0.2 Posição e montagem

O módulo é uma placa quadrada pequena (≈ 8–10 mm) com lente rosqueada, montada
**centrada no fundo do olho**, atrás do disco interno, apontando para frente.

Duas consequências mecânicas:

- **A câmera se move junto com a cabeça.** Isso é ótimo para a persona do robô
  (o olhar segue o alvo de verdade), mas significa que o *frame* da imagem gira
  com o pescoço. Qualquer lógica que misture visão e navegação precisa saber a
  pose da cabeça — e o Uno já conhece essa pose, porque é ele quem comanda os
  servos. Mais um argumento para o link SBC ↔ Uno.
- **O cabo flexiona a cada movimento.** Cabo USB fino, atravessando a junta do
  pescoço, com o robô se mexendo em apresentação. Fadiga de cabo é questão de
  quando, não de se. Precisa de laço de folga e alívio de tração na passagem.

### 0.3 ⚠️ Risco imediato: a emenda do cabo

O conector USB tem **fita isolante preta enrolada logo atrás**, sugerindo emenda
ou extensão feita à mão. Cabo USB emendado é fonte clássica de falha
intermitente — enumera na bancada, cai no meio da demo, e o sintoma parece
defeito de software.

**Antes de qualquer teste, verificar:**

1. Se a emenda tem os 4 condutores (`VBUS`, `D+`, `D−`, `GND`) e a malha.
2. Se `D+`/`D−` continuam **trançados** depois da emenda. Par não trançado a
   12 Mbps já degrada; a 480 Mbps não fecha link.
3. Continuidade e ausência de curto entre `VBUS` e `GND`.

Se houver dúvida, **testar primeiro com um cabo curto e íntegro** direto no
módulo. Só depois concluir qualquer coisa sobre o módulo em si.

### 0.4 O que ainda não dá para saber por foto

Resolução, taxa de quadros, formato (MJPEG vs. YUYV) e chipset. Isso define o
orçamento de CPU e a resolução de trabalho — e **precisa ser medido**, não
estimado. Ferramentas prontas no repositório:

```bash
./tools/identificar_camera.sh | tee camera-info.txt   # o que o módulo declara
python3 tools/testar_camera.py                        # o que ele entrega
```

Basta plugar o módulo em qualquer PC com Linux. Não precisa do robô ligado.

---

## 1. Motor Shield — restrição de SPI CONFIRMADA

O silk da placa (DeeRobot Motor Shield, L298P) é legível na foto de close:

```
D9  BRAKEB
D10 BRAKEA
D11 PWMB
D12 DIRA
D13 DIRB
```

> ✅ **Confirma a seção 3 do handoff.** `D11`/`D12`/`D13` = MOSI/MISO/SCK estão
> ocupados. O SPI por hardware do Uno está morto. O ⚠️ da seção 10 do handoff
> ("confirmar jumpers") pode ser baixado — o silk é explícito.

### 1.1 Descoberta nova: a shield expõe headers úteis

Não estava no handoff. A shield tem headers de 3 vias (`sinal / +5V / GND`)
soldados na borda:

| Header | Uso provável |
|---|---|
| `SDA` + `SCL` | **É por aqui que o PCA9685 está ligado** (I²C) |
| `D5` | livre ou servo direto |
| `A2` | livre |
| `A3` | livre |

Consequência prática: **o barramento I²C já está fisicamente exposto e
acessível.** Se a frente de visão precisar de um canal lateral com o Uno sem
mexer na UART (que o handoff já reservou para o ESP32 do painel), o I²C é o
caminho de menor atrito — o PCA9685 divide o barramento sem conflito, desde
que o endereço seja diferente.

---

## 2. PCA9685

Silk confirmado: `16 x 12-bit PWM`, bloco `I2C Address (Open=0/Closed=1)` com
pads `A5 A4 A3 A2 A1 A0` + `R/W`.

- Os pads de endereço **aparentam estar todos abertos** → endereço `0x40`
  (padrão). ⚠️ Confirmar com scanner I²C antes de assumir.
- Alimentação lógica pelo header de 4 vias (`GND / OE / SCL / SDA / VCC / V+`),
  cabo chapa saindo para a esquerda.
- `V+` (potência dos servos) vem do borne verde de 2 vias no meio da placa —
  ou seja, **os servos são alimentados por um dos bucks, não pelo Uno.** Bom
  sinal: significa que existe um trilho de potência dedicado a servos cujo
  orçamento já foi dimensionado.
- Há servos plugados em vários canais. **Contagem e mapeamento pendentes** —
  aguardando a foto de posicionamento dos servos.

---

## 3. Alimentação

Três conversores buck em cascata a partir do XT60:

| Posição | Tipo aparente | Saída |
|---|---|---|
| Superior | XL4015-type (5 A), indutor blindado | fio vermelho grosso → distribuição |
| Meio | XL4015-type, indutor toroidal | vermelho + preto → borne |
| Inferior | LM2596-type (3 A), indutor blindado | vermelho/azul |

Mais um LM2596 separado (foto de close) com saída em fio rosa/vermelho —
o fio rosa é rastreável na foto geral atravessando o compartimento.

⚠️ **Nenhuma tensão foi medida.** Todos são ajustáveis por trimpot, então o
silk não diz nada sobre a saída real. Antes de pendurar qualquer carga nova
(RPi, câmera, ESP32 extra) é obrigatório:

1. Medir a saída de cada buck com o robô ligado.
2. Medir a **corrente já consumida** em cada trilho, não só a tensão.
3. Verificar a folga do buck escolhido — um RPi 4 sozinho puxa 3 A de pico.

### 3.1 Risco observado

A distribuição é feita em **perfboard com fios soltos** e a densidade de
cabeamento é alta (visível na foto geral). Adicionar mais uma carga sem
planejar o ponto de conexão vai piorar um problema que já existe. Vale
considerar um trilho novo dedicado à visão em vez de derivar de um existente.

---

## 4. Espaço e térmica

A foto geral mostra o compartimento **densamente ocupado**: Uno + shield,
PCA9685, 3 bucks, perfboard de distribuição e um chicote de cabos volumoso,
tudo sobre suportes impressos vermelhos parafusados na base amarela.

> ⚠️ Não há volume livre óbvio para uma Raspberry Pi 4 + dissipador. Isso é uma
> restrição de projeto, não um detalhe de montagem. **Medir o vão livre real
> antes de escolher a plataforma de processamento** — junto com a medida do
> vão do peito que o handoff já pede na seção 8.1.

---

## 5. ⚠️ Conflito de barramento descoberto: a Serial do Uno

Consequência do achado da câmera, e **não está previsto no handoff**.

O Uno tem **uma única USART de hardware**. As portas `D0`/`D1` e o conector USB
são o mesmo periférico — o chip USB-serial da placa está ligado nesses pinos.

O handoff (seção 5.2) já reservou `D0`/`D1` para o ESP32 do painel. Então, se o
SBC de visão for ligado ao Uno pelo cabo USB (o caminho aparentemente óbvio),
**os dois disputam o mesmo barramento**. Não funciona.

### 5.1 Opções

**(a) SBC no USB, painel migra para `SoftwareSerial`**
O handoff já cita `SoftwareSerial` como alternativa. Funciona, mas gasta dois
pinos do Uno, é sensível a timing sob carga de interrupção, e mexe no firmware
do painel — que é justamente a frente que já está funcionando.

**(b) SBC → WiFi → ESP32 → UART → Uno** ⭐ *caminho de menor atrito*
O SBC não fala com o Uno diretamente. Fala com o ESP32 por WiFi, e o ESP32
repassa pela UART que **já existe e já está funcionando**.

```
┌──────────────┐   WiFi    ┌──────────────┐   UART    ┌──────────────┐
│  SBC Linux   │ ────────► │    ESP32     │ ────────► │ Arduino Uno  │
│   (visão)    │           │   (painel)   │           │  (atuação)   │
└──────────────┘           └──────┬───────┘           └──────────────┘
       ▲                          │ SPI
       │ USB                      ▼
  câmera do olho            display ST7789
```

Vantagens: **zero fio novo**, zero retrabalho no Uno, e o protocolo texto da
seção 6 do handoff já é extensível (`ALVO:X,Y`, `DET:FACE`, …). De quebra,
o display do peito é o lugar natural para mostrar o estado do tracking — o
que o próprio handoff aponta na seção 9.3.4. O ESP32 vira roteador de
mensagens, papel barato para quem já está ocioso entre redesenhos de tela.

Custo: latência de WiFi no laço, e o painel passa a ser caminho crítico.
Aceitável se a visão não fechar malha de controle rápida — o que depende do
objetivo de CV.

**(c) I²C, com o SBC no barramento já exposto pela shield**
Tentador (a shield expõe `SDA`/`SCL`), mas o Uno já é *master* do PCA9685.
Dois masters exigem arbitragem, ou o Uno vira slave e perde o controle dos
servos. Descartar salvo motivo forte.

---

## 6. O que as fotos NÃO resolveram

- [ ] **Especificações da câmera** — resolução, FPS, formato, chipset.
      Não é observável por foto; medir com as ferramentas em `tools/`.
- [ ] **Integridade da emenda do cabo USB** (ver 0.3). Bloqueante.
- [ ] Contagem e mapeamento dos servos por canal do PCA9685. Sabe-se que os
      canais **0–3 estão livres** e que a ocupação começa no 4 — relevante caso
      a câmera venha a precisar de pan/tilt próprio.
- [ ] Tensões e correntes reais dos trilhos de alimentação.
- [ ] **Volume livre para o SBC.** Agora é pergunta obrigatória, não opcional:
      a arquitetura exige um computador embarcado e o compartimento já está
      cheio. Medir antes de escolher a placa.
