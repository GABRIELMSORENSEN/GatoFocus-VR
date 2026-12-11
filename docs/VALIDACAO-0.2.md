# Validação 0.2.0 — 6 de novembro de 2026

- 22 testes unitários/UDP: aquisição, associação, oclusão, fluxo óptico com
  deslocamento conhecido e rejeição de quadro apagado, geometria de coração,
  debounce, tipos OSC, liberação de expressão, troca de avatar e porta ocupada,
  transformação do recorte corporal e descarte de articulações ocultas.
- Inferência real do Hand Landmarker em foto de referência oficial: palma
  aberta reconhecida. Coração/paz e reações em avatares não validados no jogo.
- Pose Landmarker real na foto de referência: três pessoas, 33/33/25 pontos
  considerados visíveis nos seus recortes individuais.
- Pipeline Windows Graphics Capture + modelos reais em janela própria:
  22 atualizações/s, detector 11,4 ms, fluxo 1,33 ms, corpo 16 ms; 33 pontos
  corporais e 21 de uma mão no alvo. Cerca de 291 MB no processo de teste e
  39,5% de um núcleo lógico. Não representa uso total da CPU nem FPS do jogo.
- Identidade de processo simulada somente nesse ensaio; imagem e captura
  nativas reais. Zero envios OSC. Minimizar suspendeu a captura; restaurar
  retomou; pausar limpou o alvo; as três threads permaneceram vivas.
- Painel nativo e editor de reações abertos; erro numérico e salvamento
  isolado testados, sem persistir parâmetros falsos. Auditoria estática sem
  achados; não substitui a avaliação visual/acessibilidade completa.

Arquivos locais de evidência: `.work/pipeline-02.json`,
`.work/skeleton-02.png`, `.work/reactions-ui.png` e `.work/main-ui-02.png`.
`GatoFocusVR.exe --self-test` verifica os hashes e executa inferência dos três
modelos empacotados, sem captura ou OSC. Relatório em
`%LOCALAPPDATA%/GatoFocusVR/package-check.json`.

**Pendente:** qualidade e latência com os avatares estilizados do usuário,
captura do compositor no headset, FPS em jogo, mapeamento das expressões e
confirmação visual das reações. Não houve publicação desta atualização no
GitHub durante este trabalho.
