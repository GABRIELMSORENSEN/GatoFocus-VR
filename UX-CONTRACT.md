# Contratos do painel Windows

Interface nativa CustomTkinter, em português. Tokens: `gatofocus/theme.py`;
proporções e comportamento da prévia pertencem a `gatofocus/ui.py`.

| Capacidade | Responsável | Contrato | Verificação |
|---|---|---|---|
| Select/Listbox | ttk.Combobox em ReactionEditor | Popup nativo do Windows, teclado, altura limitada e filtro por digitação; configurações gerais mantêm CustomTkinter existente | scripts/verify_ui.py |
| Form | ReactionEditor + gestures.validate_mapping | Parâmetros do catálogo OSC local, valores tipados, erro inline e salvamento explícito | tests/test_reactions.py |
| Feedback | Labels de estado + ReactionEditor.message | Sem confirmação nativa; pausa/desativação liberam a expressão enviada | tests/test_reactions.py |

Origem funcional: solicitação do usuário para acompanhamento rápido e gestos
visuais com expressões já existentes. O OSC de avatar segue
https://docs.vrchat.com/docs/osc-avatar-parameters . Nenhum valor numérico de
expressão é deduzido do nome; o usuário escolhe o parâmetro e os valores.

Mapeamentos persistem por ID de avatar. `/avatar/change` recebido do VRChat
confirma o ID ativo; sem confirmação ou com porta 9001 ocupada, reações não
são enviadas. O olhar independe dessa porta. Gestos são experimentais,
interpretados da imagem; não identificam o dono da mão nem medem toque/distância.

O editor não bloqueia captura, fecha com Escape, reaproveita janela já aberta
e mantém erros e confirmação no próprio formulário. A lista pode conter
nomes técnicos longos; a caixa de combinação é editável para leitura/filtro.
