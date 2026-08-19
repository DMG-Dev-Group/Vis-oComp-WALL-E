# VisaoComp-WALL-E

Frente de **visão computacional** da réplica funcional do WALL-E (LARP / SH — UNDB, São Luís/MA).

> **Status:** levantamento. A câmera do olho já foi identificada — é **USB (UVC)**,
> o que obriga um computador Linux embarcado. Falta definir o objetivo de CV e
> a plataforma de processamento.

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

## Ferramentas

| Script | Uso |
|---|---|
| [`tools/identificar_camera.sh`](tools/identificar_camera.sh) | Lê o que a câmera **declara**: chipset, formatos, resoluções, FPS |
| [`tools/testar_camera.py`](tools/testar_camera.py) | Mede o que ela **entrega de fato**, por modo, e salva amostras |

Basta plugar o módulo em qualquer PC com Linux — não precisa do robô ligado.

## Restrições (não negociáveis)

- **A câmera é USB/UVC** → exige computador Linux embarcado. Uno e ESP32 não
  têm USB host; não é questão de otimizar firmware.
- **Arduino Uno está fora** para processamento de imagem — 2 KB SRAM, 16 MHz.
- **SPI de hardware do Uno indisponível** — o Motor Shield ocupa D11/D12/D13.
- **A USART do Uno é única e já está reservada** para o ESP32 do painel.
  Ligar o SBC via USB no Uno conflita. Ver `OBSERVACOES-FOTOS.md` §5.
- Espaço interno e dissipação térmica são restrições reais, não teóricas.

## Próximos passos

1. **Verificar a emenda do cabo USB da câmera** — risco de falha intermitente.
2. **Caracterizar a câmera** com os scripts de `tools/`.
3. **Definir o objetivo de CV** — determina a plataforma e o pipeline.
4. **Medir**: vão livre interno para o SBC, tensões e correntes dos bucks.
