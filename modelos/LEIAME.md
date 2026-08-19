# Modelos

## `face_detection_yunet_2023mar.onnx`

Detector de rosto YuNet, usado como padrão pelo pipeline.

| | |
|---|---|
| Origem | [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) |
| Autores | Shiqi Yu, Yuantao Feng |
| Licença | MIT (ver `LICENSE` no diretório do modelo, no repositório de origem) |
| Tamanho | 232.589 bytes |
| SHA-256 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |

### Por que vai versionado junto

São 230 KB — cabe no repositório sem incomodar, e evita que o projeto dependa
de download na hora de rodar. Numa apresentação sem rede confiável, isso é a
diferença entre funcionar e não funcionar.

### Por que este e não Haar

O OpenCV 5.0 removeu o `CascadeClassifier` e parou de distribuir os XML de
cascade. Como `pip install opencv-python` hoje instala a 5.0, um pipeline
baseado em Haar quebraria em máquina nova. O YuNet funciona no 4.8+ e no 5.x.

Além da compatibilidade, ele é melhor no que este projeto precisa: pega rosto
de perfil (importante, porque as pessoas não ficam de frente para o robô),
aguenta luz irregular, e devolve confiança e 5 marcos faciais — os marcos ainda
não são usados, mas abrem caminho para estimar direção do olhar depois.

### Como baixar de novo, se o arquivo sumir

O arquivo é armazenado com Git LFS, então a URL `raw.githubusercontent.com`
devolve um ponteiro de texto de 131 bytes em vez do modelo. Use o endpoint de
mídia:

```bash
curl -L -o modelos/face_detection_yunet_2023mar.onnx \
  "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"

# confira a integridade — se o tamanho der 131 bytes, você baixou o ponteiro
sha256sum modelos/face_detection_yunet_2023mar.onnx
```
