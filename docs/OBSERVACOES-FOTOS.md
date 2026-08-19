# Observações por inspeção fotográfica

Registro do que as fotos do interior do robô permitem **confirmar**, **refinar**
ou **derrubar** em relação ao `HANDOFF-HARDWARE.md`.

Regra: nada aqui substitui multímetro. Itens marcados ⚠️ continuam não medidos.

**Data da inspeção:** 19/08/2026
**Fotos analisadas:** visão geral do compartimento, PCA9685 (close), Motor Shield
(close), buck LM2596 (close), conjunto de 3 bucks + XT60.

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

## 5. O que as fotos NÃO resolveram

- [ ] **Módulo do olho direito** — não aparece em nenhuma foto interna. Continua
      totalmente em aberto (modelo, interface, se está conectado).
- [ ] Contagem e mapeamento dos servos por canal do PCA9685.
- [ ] Tensões e correntes reais dos trilhos.
- [ ] Se sobra alguma via livre do chicote até a cabeça (relevante: uma câmera
      CSI/USB no olho precisa de caminho físico do olho até o processador).
