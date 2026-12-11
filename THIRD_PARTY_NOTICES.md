# Dependências e atribuições

- **YOLOX-Nano**, Megvii-BaseDetection, Apache-2.0. Modelo oficial `0.1.1rc0/yolox_nano.onnx`; licença completa em `models/YOLOX-LICENSE`. Dados originais COCO; o modelo não foi treinado especificamente em VRChat por este projeto.
- **OpenVR**, Valve Corporation, BSD-3-Clause. Revisão fixada em `assets/dependencies.json`; licença completa em `vendor/openvr/LICENSE` (e `licenses/openvr` no pacote).
- **Windows Capture**, NiiightmareXD, MIT, versão 2.0.1.
- **ONNX Runtime**, Microsoft, MIT, versão 1.31.1.
- **OpenCV**, Apache-2.0; **NumPy**, BSD-3-Clause; **Pillow**, MIT-CMU; **CustomTkinter**, MIT; **psutil**, BSD-3-Clause.
- **Python**, PSF License; **PyInstaller**, GPL com exceção de distribuição de aplicações empacotadas.

O pacote preserva arquivos de licença distribuídos junto das bibliotecas. Não inclui imagens de jogadores nem o conjunto privado de exemplos. Marca VRChat e SteamVR pertencem aos respectivos titulares; projeto comunitário independente.
## MediaPipe (0.4.0)

MediaPipe 0.10.32, Google, Apache-2.0: https://github.com/google-ai-edge/mediapipe . Face Landmarker, Gesture Recognizer e Pose Landmarker Lite float16 v1, arquivos oficiais Google. URLs e SHA-256 fixados em `assets/dependencies.json`; os três arquivos são iguais aos usados pelo MimoTrack 0.3.0. Nenhum peso foi treinado ou alterado neste projeto. Licença completa em `models/MEDIAPIPE-LICENSE`.

Documentação: https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker e https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer . A coleta de dependências preserva licenças do pacote MediaPipe. Modelos não incluem imagens ou exemplos pessoais.

Parâmetros faciais: https://docs.vrcft.io/docs/tutorial-avatars/tutorial-avatars-extras/parameters . O Focus implementa seu próprio emissor e não redistribui o aplicativo VRCFaceTracking.
