# Validação 0.3.2 — 11 de novembro de 2026

- 25 testes passaram: 21 anteriores, IDs locais independentes de pessoas,
  seleção de cabeça/mãos separadas, descarte de pose ausente e formato OSC
  oficial de quatro floats `/tracking/eye/LeftRightPitchYaw`.
- Pipeline WGC controlado com a captura nativa e modelos reais reconheceu
  quatro pessoas, manteve seus IDs durante movimento e calculou alvos esquerda
  e direita distintos usando pessoas separadas. Checagem de finitude passou.
- Esqueleto estimado com 33 pontos; mão selecionada com 21 landmarks.
  Captura suspendeu ao minimizar, retomou ao restaurar e pausar limpou o foco.
- Emissão OSC foi desativada durante o teste. O identificador de processo
  VRChat foi simulado para testar a janela pertencente ao usuário.
- Desempenho do pipeline controlado: 24 atualizações/s, 12,8 ms detector,
  46 ms em duas poses do lote, 302 MB e 46,1% de um núcleo lógico na execução
  de teste. Estes valores não representam FPS total no VRChat/headset.

Validação real do movimento no avatar requer observar a resposta no VRChat com
o modo de olhos independentes ativo; o resultado depende do avatar aceitar
`/tracking/eye/LeftRightPitchYaw` e de cada pessoa/parte continuar visível.
