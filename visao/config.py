"""
Parâmetros de ajuste do pipeline de visão, num lugar só.

Regra do projeto: nenhum número mágico espalhado pelo código. Tudo que se
ajusta na prática (e quase tudo se ajusta) mora aqui, com o motivo escrito.
Assim dá para calibrar sem caçar constante em cinco arquivos.
"""

from dataclasses import dataclass, field


@dataclass
class ConfigCamera:
    indice: int = 0
    """Índice de /dev/videoN. Se houver webcam integrada no notebook, a do
    WALL-E provavelmente é 1 ou 2 — confira com ./tools/identificar_camera.sh"""

    largura: int = 640
    altura: int = 480
    """640x480 é proposital, não preguiça. Detecção de rosto não melhora com
    resolução alta — o detector reduz a imagem internamente de qualquer jeito —
    e resolução menor deixa margem de CPU para quando isso migrar pro SBC."""

    fourcc: str = "MJPG"
    """MJPEG quando o módulo suportar: comprime a bordo, libera banda USB.
    Use "" para deixar o driver escolher."""

    buffer_minimo: bool = True
    """Mantém o buffer do driver em 1 quadro. Sem isso a captura acumula
    atraso: você processa uma imagem de meio segundo atrás e o controle
    oscila sem motivo aparente."""


@dataclass
class ConfigDeteccao:
    detector: str = "yunet"
    """"yunet" (padrão; funciona no OpenCV 4.8+ e 5.x) ou "haar" (só 4.x —
    o OpenCV 5 removeu o CascadeClassifier). Ver visao/deteccao.py."""

    intervalo: int = 1
    """Detectar a cada N quadros. 1 = todo quadro. Subir para 2 ou 3 alivia
    a CPU quando isso for para o SBC — o rastreador segura o alvo no meio."""

    tamanho_min_rel: float = 0.10
    """Menor rosto aceito, como fração da altura do quadro. Corta ruído de
    fundo — e a essa distância o rosto já não é alvo interessante."""

    # --- YuNet ---
    confianca_min: float = 0.6
    """Score mínimo (0–1). Abaixo de ~0.5 começam a aparecer falsos positivos
    em textura de parede; acima de ~0.8 ele perde rosto de perfil."""

    nms_limiar: float = 0.3
    """Supressão de não-máximos: quanto duas caixas podem se sobrepor antes de
    serem consideradas o mesmo rosto."""

    modelo_yunet: str = "modelos/face_detection_yunet_2023mar.onnx"
    """Relativo à raiz do projeto. Vai versionado junto (~230 KB)."""

    # --- Haar (só OpenCV 4.x) ---
    escala: float = 1.15
    """scaleFactor. Menor = mais sensível e mais lento. Abaixo de 1.05 não
    compensa."""

    vizinhos: int = 6
    """minNeighbors. Maior = menos falso positivo, mais rosto perdido.
    5–8 é a faixa útil."""


@dataclass
class ConfigRastreio:
    criterio: str = "maior"
    """Como escolher o alvo quando há vários rostos:
       "maior"   -> quem está mais perto. Bom para interação. (padrão)
       "central" -> quem já está mais perto do centro. Troca menos de alvo.
       "estavel" -> quem estiver mais perto do alvo anterior. Mais grudento."""

    suavizacao: float = 0.35
    """Peso do quadro novo na média exponencial (0–1). Menor = mais suave e
    mais atrasado. O Haar treme bastante, então suavizar não é luxo: sem isso
    o pescoço vibra parado."""

    quadros_ate_perder: int = 12
    """Quantos quadros sem detecção antes de declarar alvo perdido. A ~25 fps
    isso é meio segundo — cobre piscada, virada rápida de cabeça e falha
    esporádica do detector sem largar o alvo."""


@dataclass
class ConfigControle:
    """
    Malha de servovisão: erro na imagem -> velocidade angular do pescoço.

    Escolha de projeto importante: a saída do PID é VELOCIDADE (graus/s), não
    posição. O ângulo é a integral dela. Como a câmera se move junto com a
    cabeça, mexer o servo muda o próprio erro — a planta já é um integrador.
    Nessa formulação um controlador proporcional puro já zera erro em regime,
    e é por isso que `ki` vem 0: com integrador em série, Ki quase só
    contribui com sobressinal e windup.
    """

    kp: float = 55.0
    """Ganho principal, em (graus/s) por unidade de erro normalizado. Erro
    vale ±1 na borda do quadro. Suba até começar a ultrapassar o alvo, depois
    volte ~30%."""

    ki: float = 0.0
    kd: float = 3.5
    """Amortece a chegada no alvo. Se o pescoço tremer, o suspeito é o kd
    amplificando ruído do detector — baixe kd antes de mexer no kp."""

    zona_morta: float = 0.05
    """Erro normalizado abaixo do qual o controle não age. Sem isso o servo
    fica caçando o último pixel e zumbindo parado — feio e desgasta engrenagem."""

    velocidade_max: float = 90.0
    """Teto de graus/s. Segurança mecânica e evita que um falso positivo do
    outro lado da sala jogue a cabeça de uma vez."""

    # Limites mecânicos. ⚠️ PROVISÓRIOS — medir no robô antes de ligar servo.
    pan_min: float = 45.0
    pan_max: float = 135.0
    pan_centro: float = 90.0

    tilt_min: float = 60.0
    tilt_max: float = 120.0
    tilt_centro: float = 90.0

    inverter_pan: bool = False
    inverter_tilt: bool = True
    """Depende de como a corneta do servo foi montada. Se a cabeça fugir do
    rosto em vez de seguir, é aqui que se corrige — não no sinal do kp."""

    retorno_ao_centro_s: float = 2.5
    """Segundos sem alvo até a cabeça voltar devagar para o centro. Dá vida
    ao robô: ele "procura" em vez de congelar torto."""

    velocidade_retorno: float = 25.0
    """Graus/s no retorno. Deliberadamente lento — movimento de descanso."""


@dataclass
class Config:
    camera: ConfigCamera = field(default_factory=ConfigCamera)
    deteccao: ConfigDeteccao = field(default_factory=ConfigDeteccao)
    rastreio: ConfigRastreio = field(default_factory=ConfigRastreio)
    controle: ConfigControle = field(default_factory=ConfigControle)
