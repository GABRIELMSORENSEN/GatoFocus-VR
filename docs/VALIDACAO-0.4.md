# Validação 0.4.0 — Windows x64

- 37 testes passaram, incluindo cache de rosto, troca de pessoa, limites do olhar, coordenadas v2, canais binários e retorno ao neutro.
- Integração real por UDP local isolado, com processo/catalogação do jogo simulados: deboche produziu simultaneamente ângulo ocular para cima, canal facial de olhar e sobrancelha franzida; terminou em neutro; pausa liberou EyeTrackingActive. Nenhum pacote desse teste foi enviado ao VRChat.
- Sinal controlado: pequenas oscilações de ±0,12 grau ficaram abaixo de 0,02 grau de desvio padrão após estabilização; mudança de alvo chegou a menos de 0,2 grau em um segundo. Não é medição dos olhos reais do usuário.
- Modelos locais carregaram e executaram. Retrato público MediaPipe de teste: 478 pontos, 52 coeficientes, inferência facial de 19,2 ms em uma amostra. Não é benchmark de avatares anime.
- Captura WGC real de janela controlada: alvo encontrado, 219 quadros, aproximadamente 24 Hz, 335 MB de RAM, pausa ao minimizar a janela capturada e retomada ao restaurar. CPU de 52,3% de um núcleo no intervalo de teste; não representa custo medido no VRChat.
- Interface nativa: editor, seleção, validação de valores, redimensionamento e encerramento dos workers passaram.
- Executável possui `--self-test` para verificar hashes e inferência sem captura/OSC; relatório em `%LOCALAPPDATA%\GatoFocusVR\package-check.json`.

VRChat e SteamVR não estavam rodando durante estes testes. Movimentos visíveis no avatar, fidelidade humana percebida, desempenho em mundos cheios e captura física do Quest permanecem sem validação. O modo PC precisa que a janela do jogo continue renderizando; minimizar o Focus é permitido, minimizar o jogo pausa a captura.
