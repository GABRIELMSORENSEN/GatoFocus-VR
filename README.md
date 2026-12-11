<p align="center"><img src="assets/logo.svg" width="560" alt="GatoFocus VR"></p>

# Olhar por estimativa para VRChat

## Novidades 0.4.0 — rosto e olhos expressivos

- **Face tracking por estimativa, sem webcam:** usa os mesmos modelos locais de rosto, gestos e corpo do MimoTrack para analisar a pessoa escolhida na imagem do jogo.
- **Automático:** reage a pistas visuais reconhecidas (sorriso, sobrancelhas franzidas, boca/olhos de surpresa, paz, palma, polegar ou coração). A decisão usa regras explícitas sobre a saída dos modelos; não interpreta conversas nem mede seu estado emocional.
- **Manual:** escolha Deboche, Bravo, Sorriso, Surpresa, Triste, Carinho, Tímido, Curioso ou Piscar. “Voltar ao neutro” libera a expressão. Deboche e piscar terminam automaticamente; os demais ficam até trocar, neutralizar ou pausar.
- **Deboche:** arco de olhos para cima e para o lado, sobrancelhas franzidas, olhos semicerrados e boca pressionada. Timidez combina sorriso com olhar de lado; tristeza abaixa o olhar; curiosidade levanta uma sobrancelha.
- **Olhos estáveis:** zona de estabilidade, limites de velocidade/aceleração e transições suaves. Sem tremor aleatório. Novas configurações usam olhos sincronizados; configurações antigas de olhos independentes são preservadas.
- **Rosto detalhado:** foco no centro dos olhos, em cada olho, nariz ou boca. São usados 478 pontos e 52 coeficientes do Face Landmarker quando o rosto é reconhecido. Pontos faciais/corporais ausentes não são inventados.
- Os controles de expressões estão no início do painel. O seletor de pessoas e partes do corpo continua disponível abaixo.

### Ativar expressões

Inicie o Focus, ative OSC no VRChat e selecione **Automático** ou **Manual** no painel de face tracking. Reative OSC ou recarregue o avatar para confirmar sua identidade via `/avatar/change`. O modo manual também funciona sem captura de imagem, desde que o jogo e OSC estejam disponíveis.

Avatares com canais VRCFaceTracking **v2** expostos no catálogo OSC recebem boca, sobrancelhas, pálpebras e olhar automaticamente. O app usa apenas canais existentes, com suporte a Float e Bool binário; os olhos v2 acompanham o mesmo movimento suavizado enviado pelo OSC de olhar. Para menus personalizados, use **Configurar reações** e informe os valores reais do avatar. Coração gráfico nos olhos exige que o avatar já possua esse efeito.

O Focus não cria blendshapes ausentes. Não use MimoTrack ou outro emissor simultaneamente nos mesmos canais, pois as saídas podem disputar o movimento. A porta de retorno 9001 não é tomada de outro programa: se ocupada, o painel informa e suspende as expressões.

O modo automático descarta dados antigos, exige persistência antes de reagir e retorna ao neutro ao perder pistas. Pausar/fechar libera os canais que o app ativou. A análise facial é limitada aos alvos selecionados, com recortes de até 384 pixels, fila do quadro mais recente e intervalo adaptativo.

**Limite:** avatares anime, rostos pequenos e oclusos podem não ser reconhecidos. Isso é animação estimada; não lê seus olhos ou sua expressão real dentro do Quest. [Validação desta versão](docs/VALIDACAO-0.4.md).

### Seleção de foco preservada

Cada foco possui seletores de pessoa, categoria e parte do corpo. O foco padrão mantém uma pessoa por vez. “Olhos independentes” permite escolher um destino diferente por olho, inclusive pessoas diferentes. IDs são temporários e locais, sem identificar contas ou jogadores. O acompanhamento entre inferências usa fluxo óptico.

## Novidades 0.2.0

### Esqueleto visual

**Entender corpo e cabeça** adiciona o Pose Landmarker Lite: 33 pontos do
corpo (rosto, ombros, cotovelos, punhos, quadril, joelhos, tornozelos e pés).
O detector de mãos adiciona 21 pontos por mão, incluindo as articulações dos
cinco dedos. **Mostrar esqueleto e dedos** desenha os ossos na prévia;
desligar somente o desenho mantém a análise ativa.

Cabeça, pescoço, peito e centro do quadril recebem centros derivados. Quadril
é a referência aproximada para a região dos glúteos: o modelo não segmenta
glúteos ou seios individualmente. Pontos ocultos ou com baixa confiança são
descartados. Cabeça confiável refina o destino do olhar e acompanha o fluxo
óptico até a próxima atualização do esqueleto. Sem pontos suficientes, volta
ao detector de pessoas. Não controla seu corpo nem publica rastreadores.

Corpo é analisado somente no recorte da pessoa em foco, até aproximadamente
3 Hz, na mesma thread de percepção com orçamento adaptativo; o desenho
continua leve. Esse esqueleto é uma estimativa da imagem, sem conhecimento
dos ossos reais do avatar remoto. A precisão em avatares anime precisa de
teste dentro do jogo.

- Captura e acompanhamento óptico em até 30 Hz, com detector separado em
  6/10/15 Hz e redução automática do ritmo se a inferência pesar.
- Seleção inicial com permanência de 0,18 s; troca de pessoa continua em
  0,65 s para evitar saltos. A suavização padrão passou de 180 para 70 ms.
- Detecção **experimental** de mãos usando MediaPipe local: coração com duas
  mãos, paz, palma aberta e mão próxima do centro da câmera. Olhar para as
  mãos pode ser desligado sem desligar o acompanhamento de pessoas.
- Gestos rodam em outra thread, até 5 Hz, com limite adaptativo de trabalho.
  A fila mantém somente o quadro mais recente. Não usa webcam, nuvem ou LLM.

Abra **Configurar reações**, escolha seu avatar e associe cada gesto ao
parâmetro de expressão existente, informando valores para ativar e liberar.
Para olhos de coração, o avatar precisa já ter esse efeito e expor seu
controle no OSC. O catálogo mostra os nomes reais, inclusive prefixos VRCFury.
O app não sabe qual número de um seletor significa coração; consulte o menu
ou Animator do avatar. Salvar ativa as reações para o avatar selecionado.

Depois de salvar, reative o OSC ou recarregue o avatar para o VRChat emitir
`/avatar/change`. Sem o ID confirmado, o programa aguarda. A porta UDP 9001
só é usada quando as reações estão ligadas. Se outro app OSC já a usa, as
reações ficam suspensas e o olhar continua. Nenhuma configuração desse outro
app é alterada. Pausar, desativar ou fechar libera o parâmetro configurado.

O reconhecimento de coração usa geometria conservadora dos pontos de duas
mãos, não um classificador treinado de coração. Avatares anime, dedos pequenos,
oclusões e iluminação podem falhar. Proximidade é somente na imagem: não
detecta toque físico e não garante a identidade de quem gesticulou.
Validação visual das reações e desempenho dentro do headset ainda pendentes.

O **GatoFocus VR** analisa a imagem do jogo, escolhe um avatar próximo ao centro da visão e envia uma direção de olhar pelo OSC oficial do VRChat. Mantém **um alvo por vez**, acompanha seu movimento e exige um breve tempo de foco antes de trocar de pessoa.

**Versão inicial de testes para Windows 10/11 x64.** O detector reconhece pessoas; avatares muito estilizados, pequenos, parcialmente ocultos ou sem forma humana podem não ser reconhecidos. Não é medição dos seus olhos reais nem reconhecimento da identidade dos jogadores.

![Painel do GatoFocus VR](assets/app.png)

## Baixar e abrir

1. Baixe o executável Windows x64 nas [Releases](https://github.com/GABRIELMSORENSEN/GatoFocus-VR/releases).
2. Abra **GatoFocusVR-0.4.0-Windows-x64.exe**. Não precisa instalar Python.
3. No VRChat, ative **Menu de ações → Opções → OSC → Ativado**. O avatar precisa ter olhos/eye-look configurados.
4. Escolha a fonte e clique em **Iniciar rastreamento**.
5. Mantenha um avatar próximo ao centro por aproximadamente 0,18 segundo; a primeira detecção acrescenta seu intervalo de análise. O retângulo verde mostra o único alvo acompanhado.

Os modelos já estão incluídos no executável. Não há conta, API paga nem download de modelo durante o uso.

## PC agora, Quest depois

| Fonte | Como usar | Janela pequena, coberta ou minimizada |
|---|---|---|
| **PC · Janela do VRChat** | VRChat em **Desktop (Non-VR)**. Captura pela API Windows Graphics Capture. | O GatoFocus pode ficar minimizado. A janela do jogo pode ficar pequena ou coberta, mas deve permanecer restaurada e renderizando. Se o jogo for minimizado ou parar de enviar quadros, o envio do olhar é suspenso. |
| **Quest · SteamVR** | Quest conectado ao PC pelo SteamVR; VRChat rodando em VR. Captura diretamente a textura do compositor. | O tamanho da janela espelhada do jogo não determina a captura. A implementação usa a textura do headset; a validação real com Quest ainda está pendente. |

O modo Quest requer **PCVR via SteamVR**. Não é um APK para o VRChat standalone do Quest. Não instala driver nem altera Standable, ALVR, Virtual Desktop, Steam Link ou as configurações do SteamVR.

No modo PC, a conversão para ângulos usa uma estimativa inicial de 60° de campo de visão vertical; mudar o FOV do jogo pode alterar a amplitude do olhar. Em VR, a projeção e a rotação do olho vêm do SteamVR. Não envia comandos de câmera, mouse, corpo ou mãos.

## Controles

- **Iniciar/Pausar:** inicia ou interrompe captura e envio. Fechar encerra o processo; minimizar mantém o trabalho.
- **Equilibrado · 10 Hz:** padrão para novas configurações. Também há 6 e 15 análises por segundo. Captura, acompanhamento entre detecções e envio do olhar chegam a 30 Hz, sem exigir uma inferência pesada a cada quadro.
- **Área de foco:** limita a região em que uma nova pessoa pode ser escolhida.
- **Detecção:** mais sensível ajuda em avatares difíceis, mas pode aumentar falsos positivos.
- **Evitar troca de pessoa:** mantém o alvo atual enquanto ele continuar associado visualmente.
- **Escolher novamente:** solta o alvo e recomeça pelo centro.
- **Mostrar prévia:** pode ser desligado para reduzir trabalho da interface.

O rastreamento tolera uma oclusão breve e abandona o alvo após aproximadamente 0,85 segundo sem associação. Cruzamentos entre pessoas parecidas ainda podem causar trocas. Ao parar o envio, o VRChat volta ao comportamento automático após o timeout próprio de cerca de 10 segundos. Piscadas continuam sob controle do jogo.

## Exemplos de avatares para treinamento posterior

Entre pelo PC e use **Salvar exemplo de avatar** quando houver uma imagem. O editor congela aquele quadro: arraste retângulos em todos os avatares visíveis, remova erros com o botão direito e salve.

Os exemplos ficam somente em `%LOCALAPPDATA%\GatoFocusVR\examples`, como PNG + rótulos YOLO normalizados da classe `person`. Cada exemplo inclui metadados indicando que **o treinamento ainda não foi aplicado**. O botão não finge treinar o modelo: esta versão coleta/corrige dados; o ajuste dos pesos precisa de uma etapa posterior com conjunto de validação. O mesmo detector e esses exemplos podem servir ao modo PC e ao modo Quest, mas convém incluir imagens dos dois modos.

Não há gravação contínua nem envio automático dessas imagens ao GitHub ou à internet. Revise o conteúdo antes de compartilhar exemplos.

## Desempenho e validação

YOLOX-Nano ONNX: **3.659.407 bytes**, execução na CPU com duas threads, entrada 416 × 416. A captura SteamVR reduz a imagem na GPU antes da leitura pela CPU. Há um custo adicional; nenhum software de visão garante impacto zero no FPS.

Neste PC, o teste isolado de uma imagem com pessoas ficou em aproximadamente **10 ms por análise** (mediana, 20 execuções; não é medição de FPS do VRChat). O painel mostra o consumo do próprio processo e a latência de inferência. Detalhes e limites: [VALIDATION.md](docs/VALIDATION.md).

## Compilar

Python 3.11 x64 e Visual Studio Build Tools 2022 com C++/Windows SDK. O caminho padrão do compilador está em `scripts/build_native.cmd`; ajuste-o se necessário.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts/setup.py
.\scripts\build_native.cmd
.\.venv\Scripts\python main.py --start
```

Para validar e empacotar:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python scripts/build.py
```

O setup verifica hashes SHA-256 das dependências em `assets/dependencies.json`. A compilação gera um EXE portátil em `build-output/release/`. Defina `GATOFOCUS_BUILD_ROOT` para escolher outro disco de compilação.

## Arquitetura e fontes

- `native/capture.cpp`: cliente OpenVR/D3D11 separado do jogo, textura do olho esquerdo e projeção.
- `gatofocus/capture.py`: captura SteamVR ou somente a janela do processo VRChat.
- `gatofocus/vision.py`: YOLOX, associação por geometria/aparência e seleção temporal do alvo.
- `gatofocus/engine.py`: análise limitada, supervisão de frames e envio suavizado.
- `gatofocus/osc.py`: olhar central ou por olho e parâmetros faciais catalogados, em `127.0.0.1:9000`.
- `gatofocus/face.py`, `expressions.py`, `eye_motion.py`: rosto percebido, reações estimadas e estabilização ocular.
- `gatofocus/ui.py` e `annotation_ui.py`: painel e exemplos locais.

Referências oficiais: [VRChat OSC Eye Tracking](https://docs.vrchat.com/docs/osc-eye-tracking), [Valve OpenVR](https://github.com/ValveSoftware/openvr), [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX), [Windows Capture](https://github.com/NiiightmareXD/windows-capture).

## Privacidade e licença

Configurações, diagnóstico e exemplos ficam em `%LOCALAPPDATA%\GatoFocusVR`. A prévia não é salva automaticamente. A rede do app em execução é usada apenas para OSC local; o script de instalação baixa dependências públicas. Não lê memória do jogo, injeta código, instala mods nem identifica jogadores por nome.

Código próprio sob [MIT](LICENSE). Bibliotecas/modelos mantêm suas licenças: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
