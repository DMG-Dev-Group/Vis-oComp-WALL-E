# VisaoComp-WALL-E

Frente de **visão computacional** da réplica funcional do WALL-E (LARP / SH — UNDB, São Luís/MA).

**Objetivo definido:** o robô segue com o olhar quem está na frente dele.

> **Status:** pipeline de rastreamento de rosto rodando no PC, com a câmera do
> olho plugada direto no USB. Ainda não comanda os servos — calcula os ângulos
> e imprime. A ponte até o robô é a próxima etapa.

## Contexto

O robô já existe e está montado. A eletrônica de **atuação** (motores, servos)
está operacional e **não deve ser alterada** por esta frente. O painel de peito
(ESP32 + display ST7789) está em implantação numa frente separada.

A câmera fica dentro do olho e é **USB (UVC)** — o que descarta Arduino e ESP32
como processadores de imagem e obriga um computador Linux no laço. Detalhes em
[`docs/OBSERVACOES-FOTOS.md`](docs/OBSERVACOES-FOTOS.md) §0.

## Começando

```bash
pip install -r requirements.txt

# 1. a câmera enumerou? o que ela suporta?
./tools/identificar_camera.sh | tee camera-info.txt

# 2. o que ela entrega de fato (resolução x FPS reais)
python3 tools/testar_camera.py

# 3. rastrear rosto, com janela de preview
python3 seguir_rosto.py --device 0
```

Se o notebook tiver webcam integrada, ela costuma ocupar o índice 0 — a do
WALL-E provavelmente é `--device 1` ou `2`.

### Na janela de preview

| Tecla | Ação |
|---|---|
| `q` / `ESC` | sair |
| `r` | recentrar a cabeça e zerar o controle |
| `e` | alternar critério de escolha de alvo (maior / central / estável) |
| `s` | salvar o quadro atual |

O círculo cinza no centro é a **zona morta**: dentro dela o controle não age,
o que evita o servo zumbir caçando o último pixel. `PAN` e `TILT` no rodapé
são os ângulos que seriam enviados ao robô.

### Calibrando

```bash
python3 seguir_rosto.py --kp 40          # mais lento e suave
python3 seguir_rosto.py --kp 70 --kd 5   # mais agressivo
python3 seguir_rosto.py --criterio estavel   # menos troca de pessoa
python3 seguir_rosto.py --sem-preview --saida nula   # medir FPS puro
```

Todos os parâmetros vivem em [`visao/config.py`](visao/config.py), comentados
com o efeito prático de cada um. Se o pescoço tremer, o suspeito é o `kd`
amplificando ruído do detector — baixe `kd` antes de mexer no `kp`.

## Arquitetura

```
camera ──► deteccao ──► rastreador ──► controle ──► saida
 (USB)      (YuNet)     (alvo único    (PID: erro    (console hoje,
                         e suavizado)   -> graus)     UDP para o robô)
```

`rastreador`, `controle`, `saida` e `config` **não importam OpenCV**, de
propósito: a lógica de controle é testável sem câmera e sem robô.

```bash
python3 testes/teste_logica.py     # controle e rastreio (não precisa de OpenCV)
python3 testes/teste_deteccao.py   # fiação da detecção (precisa de OpenCV)
```

### Detalhe que define o controle

A câmera está **dentro do olho**, então mover o pescoço muda o próprio erro
medido — a planta já é um integrador. Por isso a saída do PID aqui é
**velocidade angular**, não posição: nessa formulação um proporcional puro já
zera erro em regime, e é por isso que `ki` vem 0. O teste de malha fechada em
`testes/teste_logica.py` simula exatamente esse acoplamento.

## Caminho até o robô

```
PC/SBC ──UDP──► ESP32 (painel) ──UART──► Arduino Uno ──I²C──► PCA9685 ──► servos
```

Passar pelo ESP32 evita mexer no Uno: a UART entre eles **já existe e funciona**,
e o protocolo texto `CHAVE:VALOR\n` do handoff já é extensível. O programa já
emite nesse formato — `OLHAR:92,78`, `DET:1` — bastando trocar `--saida`:

```bash
python3 seguir_rosto.py --saida udp://192.168.0.50
```

⚠️ A USART do Uno é única e já está reservada ao painel; ligar o SBC no USB do
Uno conflita. Ver [`docs/OBSERVACOES-FOTOS.md`](docs/OBSERVACOES-FOTOS.md) §5.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `seguir_rosto.py` | Programa principal — captura, detecta, rastreia, controla |
| `visao/` | O pipeline, em camadas trocáveis |
| `tools/` | Diagnóstico da câmera (rodam sem o robô) |
| `testes/` | Testes que rodam sem câmera e sem robô |
| `modelos/` | Modelo YuNet (~230 KB, versionado — ver `modelos/LEIAME.md`) |
| `docs/HANDOFF-HARDWARE.md` | Handoff técnico da sessão anterior |
| `docs/OBSERVACOES-FOTOS.md` | O que a inspeção das fotos confirmou / levantou |

## Restrições (não negociáveis)

- **A câmera é USB/UVC** → exige computador Linux embarcado. Uno e ESP32 não
  têm USB host; não é questão de otimizar firmware.
- **Arduino Uno está fora** para processamento de imagem — 2 KB SRAM, 16 MHz.
- **SPI de hardware do Uno indisponível** — o Motor Shield ocupa D11/D12/D13.
- **A USART do Uno é única e já reservada** ao ESP32 do painel.
- Espaço interno e dissipação térmica são restrições reais, não teóricas.

## Pendências

- [ ] **Verificar a emenda do cabo USB da câmera** — risco de falha
      intermitente. Ver `docs/OBSERVACOES-FOTOS.md` §0.3.
- [ ] **Caracterizar a câmera** com os scripts de `tools/`.
- [ ] **Medir os limites mecânicos de pan/tilt** do pescoço. Os valores em
      `ConfigControle` são provisórios — conferir antes de ligar servo.
- [ ] Mapear os servos por canal do PCA9685 (canais 0–3 estão livres).
- [ ] Medir tensões e correntes dos bucks, e o vão livre interno para o SBC.
- [ ] Escolher o SBC e construir a ponte UDP → ESP32 → Uno.
