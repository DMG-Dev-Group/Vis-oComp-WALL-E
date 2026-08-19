# VisaoComp-WALL-E

Frente de **visão computacional** da réplica funcional do WALL-E (LARP / SH — UNDB, São Luís/MA).

> **Status:** levantamento. Nada de arquitetura foi fechado ainda — a definição
> depende de (a) identificar o módulo de câmera do olho e (b) mapear os servos.

## Contexto

O robô já existe e está montado. A eletrônica de **atuação** (motores, servos)
está operacional e **não deve ser alterada** por esta frente. O painel de peito
(ESP32 + display ST7789) está em implantação numa frente separada.

Esta frente adiciona **percepção visual** — e precisa fazer isso sem quebrar o
que já funciona e sem estourar o orçamento de espaço, energia e térmica de um
corpo impresso já bastante ocupado.

## Documentação

| Arquivo | Conteúdo |
|---|---|
| [`docs/HANDOFF-HARDWARE.md`](docs/HANDOFF-HARDWARE.md) | Handoff técnico da sessão anterior — inventário, arquitetura de MCUs, pinagem, protocolo UART, pendências |
| [`docs/OBSERVACOES-FOTOS.md`](docs/OBSERVACOES-FOTOS.md) | O que foi confirmado / refutado por inspeção das fotos internas |

## Restrições herdadas (não negociáveis)

- **Arduino Uno está fora** para qualquer processamento de imagem — 2 KB SRAM, 16 MHz.
- **SPI de hardware do Uno indisponível** — o Motor Shield ocupa D11/D12/D13.
- **ESP32 do painel já está comprometido** com o display. Não acumula captura + CV.
- Espaço interno e dissipação térmica são restrições reais, não teóricas.

## Próximos passos

1. Identificar o módulo do olho direito (modelo, interface, se já está ligado a algo).
2. Mapear os servos: quantidade, canais no PCA9685, função de cada um.
3. Definir o objetivo de CV — isso determina toda a arquitetura.
4. Decidir onde processa: onboard (RPi / ESP32-CAM) vs. offboard (streaming via WiFi).
