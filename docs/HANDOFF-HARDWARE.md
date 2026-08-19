# WALL-E — Documento de Handoff Técnico

**Projeto:** Réplica funcional do WALL-E
**Contexto:** LARP / Software House (SH) — UNDB, São Luís/MA
**Responsável nesta sessão:** Miguel (M) — DMG
**Data:** 19/08/2026
**Status:** Em montagem. Eletrônica de atuação operacional; painel de peito em implantação.

---

## 1. Propósito deste documento

Consolidar o estado atual do hardware e das decisões de arquitetura do WALL-E,
para permitir continuidade em outra sessão — especificamente para a frente de
**visão computacional**, que será tratada separadamente.

Tudo abaixo foi levantado por inspeção fotográfica do robô montado. Itens
marcados com ⚠️ **não foram confirmados por medição** e devem ser validados
antes de qualquer decisão elétrica.

---

## 2. Inventário de hardware (observado)

### 2.1 Controle e atuação

| Componente | Função | Interface |
|---|---|---|
| **Arduino Uno** | Controlador principal | USB / UART |
| **Motor Shield (DeeRobot, L298P)** | Acionamento dos motores DC | Empilhado sobre o Uno |
| **PCA9685** — 16ch, 12-bit PWM | Servos (olhos, pescoço, braços) | I²C (A4/A5) |
| Servos | Cabeça, olhos, braço, esteiras | Via PCA9685 |

### 2.2 Alimentação

- **3× conversores buck** (LM2596 / XL4015-type), tensões independentes
- Conector **XT60** na entrada — bateria LiPo/Li-ion
- Distribuição em protoboard/perfboard, fixada em suportes impressos vermelhos

### 2.3 Display (em implantação)

- **IPS 2.0" 240×320 RGB**, controlador **ST7789V**, interface SPI
- Silk do módulo: `GND VCC SCL SDA RES DC CS BLK`
- Lógica **3.3V** ⚠️ *confirmar presença de regulador onboard antes de energizar*
- Área ativa: **≈ 30,6 × 40,8 mm**
- Acompanha **placa adaptadora verde** (`LCD Adapter`) com IDC 10 vias
  → **passiva**: apenas rearranja pinos + expõe `CS1` para segundo display.
  Não faz level shift, não regula tensão. Descartável na montagem final.

### 2.4 Cérebro do painel

- **ESP32 DevKit v1**, 30 pinos, USB-serial **CH9102X**
- Testado e funcional
- Dedicado exclusivamente ao display + WiFi

### 2.5 Óptica / sensores nos olhos ⚠️

Nas fotos frontais, os dois olhos contêm módulos distintos:
- **Olho esquerdo:** elemento circular pequeno, aparência de lente
- **Olho direito:** módulo quadrado escuro, **aparência de câmera**

⚠️ **Não confirmado.** Identificar modelo, interface (CSI / SPI / DVP / USB) e
se já está conectado a algo. Isso é o ponto de partida da frente de visão.

### 2.6 Estrutura

- Corpo impresso em 3D — PLA amarelo (corpo) + cinza (cabeça, braços, esteiras)
- Peito com recorte retangular já existente, atualmente ocupado por uma
  **plaquinha impressa com a logo da LARP** retroiluminada por LED forte
  (simula tela, mas é estática)

---

## 3. Restrição crítica descoberta

**O SPI por hardware do Arduino Uno está indisponível.**

O Motor Shield ocupa `D11`, `D12` e `D13` (silk: `D11 PWMB`, `D12 DIRA`,
`D13 DIRB`) — que são exatamente **MOSI, MISO e SCK**.

Consequências:
- Não há SPI livre no Uno para o display
- SRAM de 2 KB inviabiliza framebuffer (240×320×16bpp = 150 KB)
- SPI por software (bit-bang) funcionaria, mas ~10× mais lento — inutilizável
  para qualquer UI com movimento

> ⚠️ **Nota de escopo:** essa mesma restrição vale para visão computacional.
> O Uno não tem RAM, clock nem barramento para processar imagem. Qualquer
> pipeline de CV exige processador dedicado.

---

## 4. Decisão de arquitetura

Adotada **separação de responsabilidades por MCU**:

```
┌─────────────────────────────┐
│  Arduino Uno                │
│  + Motor Shield (L298P)     │   ATUAÇÃO
│  + PCA9685 (I²C)            │   motores, servos, sensores
└──────────────┬──────────────┘
               │ UART2 @ 9600
               │ protocolo texto  CHAVE:VALOR\n
               ▼
┌─────────────────────────────┐
│  ESP32 DevKit v1            │   INTERFACE
│         │ SPI               │   display, WiFi, animação
│         ▼                   │
│  IPS ST7789 240×320         │
└─────────────────────────────┘
```

**Justificativa:** não altera a fiação existente (zero retrabalho), o ESP32 é
3.3V nativo (dispensa level shifter no SPI), e adiciona WiFi sem custo. O Uno
permanece exatamente como está hoje.

---

## 5. Pinagem definida

### 5.1 Display → ESP32

Escolha deliberada **evitando strapping pins** (GPIO 0, 2, 12, 15), que exigem
estado específico no boot e causam falha intermitente de inicialização.

| Display | ESP32 | Observação |
|---|---|---|
| `GND` | GND | |
| `VCC` | 3V3 | ⚠️ nunca 5V |
| `SCL` | **GPIO18** | SCK (VSPI) |
| `SDA` | **GPIO23** | MOSI |
| `RES` | **GPIO21** | |
| `DC`  | **GPIO22** | |
| `CS`  | **GPIO5**  | |
| `BLK` | **GPIO4**  | PWM (LEDC) — brilho e fade |

`MISO` não utilizado (display write-only).

### 5.2 Link Uno ↔ ESP32

```
Uno TX (D1) ──[1kΩ]──┬── GPIO16 (RX2)     divisor OBRIGATÓRIO 5V→3.3V
                     └──[2kΩ]── GND
Uno RX (D0) ←─────────── GPIO17 (TX2)     direto (3.3V > VIH do ATmega)
```

⚠️ Isso ocupa a Serial de hardware do Uno — **mesmo canal do upload de sketch**.
Desconectar o RX antes de gravar, ou migrar para `SoftwareSerial`.

### 5.3 Alimentação

- `VIN` do ESP32 ← **5V** de um dos bucks existentes
- 3.3V do display ← pino `3V3` do ESP32 (AMS1117 onboard, ~80 mA de carga)

---

## 6. Protocolo UART (Uno → ESP32)

Texto, uma diretiva por linha, terminada em `\n`:

| Mensagem | Significado | Faixa |
|---|---|---|
| `BAT:87` | Bateria | 0–100 |
| `MODE:AUTO` | Modo de operação | ≤ 12 chars |
| `ST:OK` | Estado | `OK` \| `WARN` \| `ERR` |
| `MSG:texto` | Linha de mensagem | ≤ 20 chars |
| `PING` | Keep-alive | — |

Timeout de link: 3 s sem recepção → indicador de heartbeat vira vermelho.

---

## 7. Software entregue

| Arquivo | Descrição |
|---|---|
| `walle_display.ino` | Firmware ESP32: splash LARP, tela de status, parser UART, fade de backlight, redesenho parcial por campo |
| `User_Setup.h` | Configuração do `TFT_eSPI` para ST7789 240×320 nesta pinagem |

**Bibliotecas:** `TFT_eSPI` (obrigatória). `LVGL` opcional se a UI evoluir para widgets.

**Princípio de design adotado:** nenhum `fillScreen()` no loop. Cada campo tem
região própria e só é redesenhado quando o valor muda — elimina flicker e
mantém o barramento SPI livre.

**Identidade visual:** preto + dourado (marca LARP). Acento vermelho `#C0181A`
reservado para estado de erro.

---

## 8. Pendências

### 8.1 Bloqueantes

- [ ] **Medir VCC/GND do módulo** — confirmar se há regulador. Sem ele, 5V queima o painel.
- [ ] Validar display em bancada (fora do robô) antes de qualquer montagem
- [ ] **Medir o vão interno do peito** (largura × altura × profundidade útil atrás)

### 8.2 Ajustes previstos no primeiro boot

| Sintoma | Parâmetro a mexer |
|---|---|
| Faixa deslocada / lixo nas bordas | `TFT_RGB_ORDER` (`TFT_RGB` ↔ `TFT_BGR`) |
| Preto e branco invertidos | `TFT_INVERSION_ON` / `OFF` |
| Pixel sujo, glitch aleatório | Baixar `SPI_FREQUENCY` (40 MHz → 27 MHz) |
| Imagem de cabeça pra baixo | `tft.setRotation(0)` → `2` |

### 8.3 Mecânica

- [ ] Dessoldar módulo azul do carrier verde (reduz pegada)
- [ ] Reimprimir bezel do peito com recorte de 30,6 × 40,8 mm + rebaixo
- [ ] Guardar a plaquinha LARP impressa como fallback

### 8.4 Estética

- [ ] Substituir placeholder do splash pela arte real da LARP
      (PNG 140×140 → `image2cpp` → RGB565 → `tft.pushImage()`; ~39 KB de flash)

---

## 9. Notas para a frente de VISÃO COMPUTACIONAL

Esta seção existe apenas para dar contexto à próxima sessão. Nada foi decidido
ainda.

### 9.1 O que já se sabe

- **O Uno está fora de cogitação** para processamento de imagem (2 KB SRAM, 16 MHz)
- **O ESP32 atual está comprometido** com o display. Um ESP32 sozinho não faz
  display SPI + captura de câmera + processamento simultaneamente com folga
- Há **aparente módulo de câmera no olho direito** — identificar antes de tudo
- O vão do peito e o interior do corpo já estão bastante ocupados: **espaço e
  térmica são restrições reais**

### 9.2 Ativo reaproveitável

A DMG já possui um **codebase Python/OpenCV/RPi.GPIO em Raspberry Pi**,
desenvolvido para o robô seguidor de linha da LARP (PID validado, detecção de
viés de faixa). A experiência de pipeline de visão em RPi é transferível
diretamente — provavelmente o caminho de menor atrito.

### 9.3 Eixos de decisão a levantar na próxima sessão

1. **Qual é o objetivo de CV?** Detecção de rosto, seguimento de objeto,
   reconhecimento, ou apenas streaming? Isso define tudo o mais.
2. **Onde processa?** Onboard (RPi / ESP32-CAM) vs. offboard (streaming para
   PC via WiFi, processamento remoto, retorno de comandos)
3. **Orçamento de energia** — a bateria atual já alimenta motores + servos +
   ESP32. Um RPi adiciona carga significativa.
4. **Integração com o painel** — a tela do peito é o lugar natural para exibir
   o resultado da visão (bounding box, estado do tracking). O protocolo UART
   da seção 6 já é extensível para isso.

---

## 10. Referências rápidas

- Motor Shield ocupa: `D11` (PWMB), `D12` (DIRA), `D13` (DIRB) ⚠️ confirmar
  jumpers — a placa tem headers de seleção
- PCA9685: os números 0–15 no silk são **canais PWM de saída**, não pinos do
  Arduino. Comunica só por I²C (A4/A5)
- Área ativa do display: **30,6 × 40,8 mm**
- ESP32 strapping pins a evitar: **GPIO 0, 2, 12, 15**
