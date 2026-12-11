import math
from pathlib import Path
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageDraw
from .theme import COLORS as C, FONT, MONO
from .engine import Engine
from .face import FACE_PARTS, draw_face
from .expressions import EXPRESSIONS


FOCUS_GROUPS = {
    "Cabeça": {"Cabeça": "head", **{label:key for key,label in FACE_PARTS.items()}},
    "Tronco": {"Peito": "chest", "Quadril": "pelvis"},
    "Braços": {"Mão esquerda": "left_hand", "Mão direita": "right_hand",
               "Cotovelo esquerdo": "left_elbow", "Cotovelo direito": "right_elbow"},
    "Mãos e dedos": {
        f"Mão {side} · {name}": f"image_{side}_{part}"
        for side in ("left", "right")
        for name, part in (("palma", "palm"), ("punho", "wrist"), ("polegar", "thumb"),
                           ("indicador", "index"), ("dedo médio", "middle"),
                           ("anelar", "ring"), ("mindinho", "pinky"))
    },
    "Pernas": {"Joelho esquerdo": "left_knee", "Joelho direito": "right_knee",
               "Pé esquerdo": "left_foot", "Pé direito": "right_foot"},
}
PART_TO_GROUP = {part: (group, label) for group, parts in FOCUS_GROUPS.items()
                 for label, part in parts.items()}


class App(ctk.CTk):
    def __init__(self, root, autostart=False):
        ctk.set_appearance_mode("dark")
        super().__init__()
        self.title("GatoFocus VR")
        self.iconbitmap(str(Path(root) / "assets/gatofocus.ico"))
        self.geometry("850x850")
        self.minsize(800, 810)
        self.configure(fg_color=C["background"])
        self.engine = Engine(root)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=28, pady=(24, 12), sticky="ew")
        ctk.CTkLabel(header, text="◉  GatoFocus", font=(FONT, 28, "bold"), text_color=C["text"]).pack(side="left")
        ctk.CTkLabel(header, text="VR  /  OLHAR POR ESTIMATIVA", font=(MONO, 11), text_color=C["muted"]).pack(side="right")
        self.state_label = ctk.CTkLabel(self, text="Preparando…", font=(FONT, 23, "bold"), text_color=C["primary"], anchor="w")
        self.state_label.grid(row=1, column=0, padx=28, pady=(0, 10), sticky="ew")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=2, column=0, padx=28, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, minsize=250)
        body.grid_rowconfigure(0, weight=1)
        preview = ctk.CTkFrame(body, fg_color=C["surface"], corner_radius=18)
        preview.grid(row=0, column=0, padx=(0, 18), sticky="nsew")
        self.preview = ctk.CTkLabel(preview, text="", fg_color=C["surface"])
        self.preview.pack(expand=True, fill="both", padx=12, pady=12)
        self.preview_var = tk.BooleanVar(value=True)
        self.preview_switch = ctk.CTkSwitch(preview, text="Mostrar prévia", variable=self.preview_var,
                                          font=(FONT, 12), progress_color=C["primary"], text_color=C["muted"])
        self.preview_switch.pack(side="bottom", before=self.preview, pady=(0, 14))
        self.skeleton_var = tk.BooleanVar(value=self.engine.config["show_skeleton"])
        ctk.CTkSwitch(preview,text="Mostrar esqueleto e dedos",variable=self.skeleton_var,font=(FONT,12),
                      progress_color=C["primary"],text_color=C["muted"],
                      command=lambda:self.engine.update(show_skeleton=self.skeleton_var.get())).pack(side="bottom",before=self.preview,pady=(0,8))
        side = ctk.CTkScrollableFrame(body, fg_color="transparent", width=250)
        side.grid(row=0, column=1, sticky="nsew")
        source = ctk.CTkOptionMenu(side, values=["PC · Janela do VRChat", "Quest · SteamVR"], font=(FONT, 13),
                                  fg_color=C["raised"], button_color=C["border"], text_color=C["text"],
                                  command=lambda v: self.engine.update(source="desktop" if v.startswith("PC") else "steamvr"))
        source.set("PC · Janela do VRChat" if self.engine.config["source"] == "desktop" else "Quest · SteamVR")
        source.pack(fill="x", pady=(0, 12))
        self.toggle = ctk.CTkButton(side, text="Iniciar rastreamento", height=48, font=(FONT, 15, "bold"),
                                   fg_color=C["primary"], hover_color="#B4D3FF", text_color=C["background"], command=self.toggle_run)
        self.toggle.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(side,text='Face tracking por estimativa',font=(FONT,13,'bold'),anchor='w').pack(fill='x',pady=(12,5))
        self.expression_mode = ctk.CTkOptionMenu(side,values=['Automático · imagem do jogo','Manual · eu escolho','Desligado'],
            command=self.change_expression_mode,font=(FONT,12))
        self.expression_mode.set('Desligado' if not self.engine.config['reactions'] else 'Manual · eu escolho' if self.engine.config['reaction_mode']=='manual' else 'Automático · imagem do jogo')
        self.expression_mode.pack(fill='x')
        self.expression_choice = ctk.CTkOptionMenu(side,values=list(EXPRESSIONS.values()),font=(FONT,12))
        self.expression_choice.set(EXPRESSIONS['eye_roll'])
        self.expression_choice.pack(fill='x',pady=(6,0))
        ctk.CTkButton(side,text='Fazer expressão manual',command=self.play_expression,fg_color=C['raised']).pack(fill='x',pady=(6,0))
        ctk.CTkButton(side,text='Voltar ao neutro',command=lambda:self.do_expression('neutral'),fg_color=C['raised']).pack(fill='x',pady=(6,0))
        self.expression_info = ctk.CTkLabel(side,text='',wraplength=238,justify='left',anchor='w',font=(FONT,12),text_color=C['primary'])
        self.expression_info.pack(fill='x',pady=(8,4))
        self.eyes_var = tk.BooleanVar(value=self.engine.config['expressive_eyes'])
        ctk.CTkSwitch(side,text='Combinar expressão e olhos',variable=self.eyes_var,font=(FONT,12),
                      command=lambda:self.engine.update(expressive_eyes=self.eyes_var.get())).pack(anchor='w',pady=(4,8))
        self.detail = ctk.CTkLabel(side, text="", wraplength=238, justify="left", anchor="w", font=(FONT, 14), text_color=C["muted"])
        self.detail.pack(fill="x", pady=(0, 14))
        self.osc_label = ctk.CTkLabel(side, text="OSC: verificando…", font=(FONT, 13), text_color=C["warning"], anchor="w")
        self.osc_label.pack(fill="x")
        self.metrics = ctk.CTkLabel(side, text="", justify="left", anchor="w", font=(MONO, 12), text_color=C["muted"])
        self.metrics.pack(fill="x", pady=(14, 18))
        self.hold_var = tk.BooleanVar(value=self.engine.config["hold"])
        ctk.CTkSwitch(side, text="Evitar troca de pessoa", variable=self.hold_var, font=(FONT, 13),
                      progress_color=C["primary"], command=lambda: self.engine.update(hold=self.hold_var.get())).pack(anchor="w")
        ctk.CTkButton(side, text="Escolher novamente", height=36, fg_color=C["raised"], hover_color=C["border"],
                      text_color=C["text"], command=self.reset_focus).pack(fill="x", pady=(12, 0))
        self.example_button = ctk.CTkButton(side, text="Salvar exemplo de avatar", height=36, fg_color=C["raised"],
                                           hover_color=C["border"], command=self.example)
        self.example_button.pack(fill="x", pady=(10, 0))
        self.gestures_var = tk.BooleanVar(value=self.engine.config["gestures"])
        ctk.CTkSwitch(side,text="Perceber gestos (experimental)",variable=self.gestures_var,
                      font=(FONT,12),progress_color=C["primary"],
                      command=lambda:self.engine.update(gestures=self.gestures_var.get())).pack(anchor="w",pady=(14,6))
        self.pose_var = tk.BooleanVar(value=self.engine.config["skeleton"])
        ctk.CTkSwitch(side,text="Entender corpo e cabeça",variable=self.pose_var,font=(FONT,12),
                      progress_color=C["primary"],command=lambda:self.engine.update(skeleton=self.pose_var.get())).pack(anchor="w",pady=(0,8))
        self.face_var = tk.BooleanVar(value=self.engine.config['face'])
        ctk.CTkSwitch(side,text='Reconhecer rosto e olhos',variable=self.face_var,font=(FONT,12),
                      command=lambda:self.engine.update(face=self.face_var.get())).pack(anchor='w',pady=(0,8))
        self.hands_var = tk.BooleanVar(value=self.engine.config["follow_hands"])
        ctk.CTkSwitch(side,text="Olhar para mãos próximas",variable=self.hands_var,
                      font=(FONT,12),progress_color=C["primary"],
                      command=lambda:self.engine.update(follow_hands=self.hands_var.get())).pack(anchor="w",pady=(0,8))
        ctk.CTkButton(side,text="Configurar reações",height=36,fg_color=C["raised"],
                      hover_color=C["border"],command=self.reaction_settings).pack(fill="x",before=self.example_button,pady=(8,0))
        self.reaction_label = ctk.CTkLabel(side,text="",wraplength=238,justify="left",anchor="w",
                                          font=(FONT,12),text_color=C["muted"])
        self.reaction_label.pack(fill="x",pady=(8,0))
        self.eye_separate_var=tk.BooleanVar(value=self.engine.config['eye_separate'])
        ctk.CTkSwitch(side,text='Olhos independentes (vesgo)',variable=self.eye_separate_var,
                      font=(FONT,12),progress_color=C['primary'],
                      command=lambda:self.engine.update(eye_separate=self.eye_separate_var.get())).pack(anchor='w',pady=(14,5))
        ctk.CTkLabel(side,text="Escolha a pessoa, a categoria e a parte do corpo para cada foco.",
                     wraplength=238,justify="left",anchor="w",font=(FONT,12),
                     text_color=C["muted"]).pack(fill="x",pady=(14,5))
        self.target_controls={}
        for key,title in [('center_target','Foco principal'),('left_eye_target','Olho esquerdo'),('right_eye_target','Olho direito')]:
            block=ctk.CTkFrame(side,fg_color=C['surface'],corner_radius=10)
            block.pack(fill='x',pady=(5,3))
            ctk.CTkLabel(block,text=title,anchor='w',font=(FONT,12,'bold'),text_color=C['text']).pack(fill='x',padx=9,pady=(7,2))
            ctk.CTkLabel(block,text='Pessoa',anchor='w',font=(FONT,10),text_color=C['muted']).pack(fill='x',padx=9)
            person=ctk.CTkOptionMenu(block,values=['Alvo em foco'],font=(FONT,11),
                                     fg_color=C['raised'],button_color=C['border'],text_color=C['text'],
                                     command=lambda label,k=key:self.select_target_person(k,label))
            person.pack(fill='x',padx=8,pady=(1,4))
            ctk.CTkLabel(block,text='Categoria',anchor='w',font=(FONT,10),text_color=C['muted']).pack(fill='x',padx=9)
            group=ctk.CTkOptionMenu(block,values=list(FOCUS_GROUPS),font=(FONT,11),
                                    fg_color=C['raised'],button_color=C['border'],text_color=C['text'],
                                    command=lambda label,k=key:self.select_target_group(k,label))
            group.pack(fill='x',padx=8,pady=(1,4))
            ctk.CTkLabel(block,text='Parte a seguir',anchor='w',font=(FONT,10),text_color=C['muted']).pack(fill='x',padx=9)
            part=ctk.CTkOptionMenu(block,values=list(FOCUS_GROUPS['Cabeça']),font=(FONT,11),
                                   fg_color=C['raised'],button_color=C['border'],text_color=C['text'],
                                   command=lambda label,k=key:self.select_target_part(k,label))
            part.pack(fill='x',padx=8,pady=(1,8))
            self.target_controls[key]={'person':person,'group':group,'part':part}
        ctk.CTkLabel(side, text="Minimizar mantém o rastreamento.\nFechar encerra o aplicativo.", font=(FONT, 12),
                     text_color=C["muted"], justify="left").pack(anchor="w", pady=(16, 0))
        controls = ctk.CTkFrame(self, fg_color=C["surface"], corner_radius=16)
        controls.grid(row=3, column=0, padx=28, pady=(18, 12), sticky="ew")
        for col in range(3):
            controls.grid_columnconfigure(col, weight=1, uniform="settings")
        profiles = {"Leve · 6 Hz": 6, "Equilibrado · 10 Hz": 10, "Fluido · 15 Hz": 15}
        ctk.CTkLabel(controls, text="Ritmo de análise", font=(FONT, 13), text_color=C["muted"]).grid(row=0, column=0, padx=12, pady=(12, 4))
        profile = ctk.CTkOptionMenu(controls, values=list(profiles), width=210, font=(FONT, 12), fg_color=C["raised"],
                                   button_color=C["border"], text_color=C["text"],
                                   command=lambda v: self.engine.update(fps=profiles[v]))
        profile.set(next((k for k, v in profiles.items() if v == self.engine.config["fps"]), "Leve · 6 Hz"))
        profile.grid(row=1, column=0, padx=14, pady=(0, 16))
        self.focus_label = ctk.CTkLabel(controls, text=f"Área de foco · {self.engine.config['focus_radius']:.0f}°", font=(FONT, 13), text_color=C["muted"])
        self.focus_label.grid(row=0, column=1, pady=(12, 4))
        slider = ctk.CTkSlider(controls, from_=12, to=40, number_of_steps=28, width=180,
                               progress_color=C["primary"], button_color=C["primary"], command=self.focus_change)
        slider.set(self.engine.config["focus_radius"])
        slider.grid(row=1, column=1, padx=14, pady=(0, 16))
        ctk.CTkLabel(controls, text="Detecção de avatares", font=(FONT, 13), text_color=C["muted"]).grid(row=0, column=2, pady=(12, 4))
        sensitivity = ctk.CTkOptionMenu(controls, values=["Normal", "Mais sensível", "Mais seletiva"], width=190,
                                       fg_color=C["raised"], button_color=C["border"], text_color=C["text"], font=(FONT, 12),
                                       command=lambda v: self.engine.update(confidence={"Normal": .27, "Mais sensível": .16, "Mais seletiva": .4}[v]))
        confidence = self.engine.config["confidence"]
        sensitivity.set("Mais sensível" if confidence < .2 else "Mais seletiva" if confidence > .35 else "Normal")
        sensitivity.grid(row=1, column=2, padx=14, pady=(0, 16))
        self.help_text = ctk.CTkLabel(self, text="No VRChat: menu de ações → Opções → OSC → Ativado. Seu avatar precisa de olhos configurados.",
                                     wraplength=780, justify="left", anchor="w", font=(FONT, 12), text_color=C["muted"])
        self.help_text.grid(row=4, column=0, padx=28, pady=(0, 5), sticky="ew")
        ctk.CTkLabel(self, text="IA local · sem câmera · sem identificar nomes · não mede seus olhos de verdade",
                     font=(FONT, 11), text_color=C["muted"], anchor="w").grid(row=5, column=0, padx=28, pady=(0, 20), sticky="ew")
        self.photo = None
        if autostart:
            self.engine.set_enabled(True)
        self.after(250, self.refresh)

    def toggle_run(self):
        self.engine.set_enabled(not self.engine.enabled)

    def reaction_settings(self):
        from .reaction_ui import ReactionEditor
        if getattr(self,"reaction_editor",None) and self.reaction_editor.winfo_exists():
            self.reaction_editor.lift()
        else:
            self.reaction_editor = ReactionEditor(self)

    def reset_focus(self):
        with self.engine.lock:
            self.engine.reset_requested = True
            self.engine.desired = None

    def example(self):
        state, frame, config, _ = self.engine.snapshot()
        if frame is not None:
            from .annotation_ui import ExampleEditor
            ExampleEditor(self, frame, state.get("boxes", []), config["source"])

    def focus_change(self, value):
        self.focus_label.configure(text=f"Área de foco · {value:.0f}°")
        self.engine.update(focus_radius=round(value))

    @staticmethod
    def target_fields(value, fallback='primary/head'):
        if value == 'center':
            value=fallback
        if '/' not in value:
            return 'primary','head'
        person,part=value.split('/',1)
        return person,part

    def select_target_person(self,key,label):
        control=self.target_controls[key]
        person=getattr(self,'target_person_ids',{}).get(key,{}).get(label)
        if person is None:
            return
        config=self.engine.config
        current=config.get(key,'primary/head')
        fallback=config.get('center_target','primary/head')
        _,part=self.target_fields(current,fallback)
        group_label,part_label=PART_TO_GROUP.get(part,('Cabeça','Cabeça'))
        if person=='center':
            self.engine.update(**{key:'center'})
            control['group'].set(group_label)
            control['part'].set(part_label)
            return
        valid_parts=FOCUS_GROUPS[group_label]
        if part not in valid_parts.values():
            part=next(iter(valid_parts.values()))
            part_label=next(iter(valid_parts))
        control['group'].set(group_label)
        control['part'].set(part_label)
        self.engine.update(**{key:f'{person}/{part}'})

    def select_target_group(self,key,label):
        control=self.target_controls[key]
        if label not in FOCUS_GROUPS:
            return
        current=self.engine.config.get(key,'primary/head')
        fallback=self.engine.config.get('center_target','primary/head')
        person,_=self.target_fields(current,fallback)
        if person=='center':
            person='primary'
        parts=FOCUS_GROUPS[label]
        part_label,part=next(iter(parts.items()))
        control['part'].configure(values=list(parts))
        control['part'].set(part_label)
        self.engine.update(**{key:f'{person}/{part}'})

    def select_target_part(self,key,label):
        control=self.target_controls[key]
        group=control['group'].get()
        part=FOCUS_GROUPS.get(group,{}).get(label)
        if part is None:
            return
        current=self.engine.config.get(key,'primary/head')
        fallback=self.engine.config.get('center_target','primary/head')
        person,_=self.target_fields(current,fallback)
        if person=='center':
            person='primary'
        self.engine.update(**{key:f'{person}/{part}'})

    def refresh_target_controls(self,state,config):
        people=state.get('people_tracks',[])
        for key,controls in self.target_controls.items():
            value=config.get(key,'primary/head')
            fallback=config.get('center_target','primary/head')
            person,part=self.target_fields(value,fallback)
            group,part_label=PART_TO_GROUP.get(part,('Cabeça','Cabeça'))
            labels={}
            choices=[]
            if key!='center_target':
                labels['Igual ao foco principal']='center'
                choices.append('Igual ao foco principal')
            labels['Pessoa em foco']='primary'
            choices.append('Pessoa em foco')
            for entry in people:
                identifier=entry['id']
                label=f"Pessoa {identifier[1:]}"
                labels[label]=identifier
                choices.append(label)
            selected_person_label=next((label for label,identifier in labels.items() if identifier==person),None)
            if selected_person_label is None and person not in ('center','primary'):
                selected_person_label=f"Pessoa {person[1:]} (sem sinal)"
                labels[selected_person_label]=person
                choices.append(selected_person_label)
            elif person=='center' and key!='center_target':
                selected_person_label='Igual ao foco principal'
            else:
                selected_person_label='Pessoa em foco'
            if selected_person_label not in choices:
                choices.insert(0,selected_person_label)
            controls['person'].configure(values=choices)
            if controls['person'].get()!=selected_person_label:
                controls['person'].set(selected_person_label)
            self.target_person_ids=getattr(self,'target_person_ids',{})
            self.target_person_ids[key]=labels
            controls['group'].set(group)
            parts=FOCUS_GROUPS[group]
            controls['part'].configure(values=list(parts))
            controls['part'].set(part_label if part_label in parts else next(iter(parts)))

    def change_expression_mode(self, value):
        self.engine.update(reactions=value!='Desligado',reaction_mode='manual' if value.startswith('Manual') else 'automatic')

    def play_expression(self):
        key=next((k for k,v in EXPRESSIONS.items() if v==self.expression_choice.get()),'neutral')
        self.do_expression(key)

    def do_expression(self,key):
        self.engine.manual_expression(key)
        self.expression_mode.set('Manual · eu escolho')

    def refresh(self):
        state, frame, config, enabled = self.engine.snapshot()
        self.state_label.configure(text=state["state"], text_color=C["success"] if state["target"] else C["primary"])
        self.toggle.configure(text="Pausar rastreamento" if enabled else "Iniciar rastreamento")
        self.detail.configure(text=state["detail"])
        self.example_button.configure(state="normal" if frame is not None else "disabled")
        self.osc_label.configure(text="OSC: VRChat escutando" if state["osc"] else "OSC: ative no VRChat",
                                 text_color=C["success"] if state["osc"] else C["warning"])
        mode='olhos independentes' if config['eye_separate'] else 'olhar combinado'
        self.metrics.configure(text=f"{state['people']} pessoa(s) · {mode}\n{state['inference_ms']:.1f} ms · IA {state['detection_hz']:.0f} Hz\nOlhar {state['fps']:.0f} Hz · fluxo {state['flow_ms']:.1f} ms\nCPU {state['cpu']:.1f}% · RAM {state['ram_mb']} MB\n{state['packets']} envios OSC")
        from .gestures import GESTURES
        self.reaction_label.configure(text=(GESTURES.get(state['gesture'],state['gesture_detail']) if config['gestures'] else 'Gestos desativados')+'\n'+state['reaction_detail'])
        self.expression_info.configure(text=EXPRESSIONS.get(state.get('expression'),'Neutro')+' · '+state.get('expression_reason','')+'\n'+state.get('face_detail',''))
        self.eye_separate_var.set(config['eye_separate'])
        self.refresh_target_controls(state,config)
        if self.state() != "iconic":
            size = max(200, min(self.preview.winfo_width(), self.preview.winfo_height(), 450))
            if frame is not None and self.preview_var.get():
                # Keep the source aspect ratio; the normalized gaze frame remains accurate.
                width, height = size, round(size * frame.shape[0] / frame.shape[1])
                if height > size:
                    width, height = round(size * frame.shape[1] / frame.shape[0]), size
                image = Image.fromarray(frame[:, :, ::-1]).resize((width, height))
                draw = ImageDraw.Draw(image)
                if config["show_skeleton"] and state["capture"]:
                    import time
                    from .skeleton import draw_skeleton
                    for skeleton in state.get('skeletons',{}).values():
                        if time.monotonic()-skeleton.get('time',0)<.9:
                            draw_skeleton(draw,(width,height),skeleton,None,C["primary"],C["warning"])
                    draw_skeleton(draw,(width,height),None,state["hands"],C["primary"],C["warning"])
                    for detected_face in state.get('faces',{}).values():
                        if time.monotonic()-detected_face.get('time',0)<.65:
                            draw_face(draw,(width,height),detected_face,C['success'])
                for box in state.get("boxes", []):
                    draw.rectangle(tuple(v * s for v, s in zip(box, [width,height,width,height])), outline=C["muted"], width=1)
                if state["target"]:
                    b = state["target"]
                    draw.rectangle(tuple(v * s for v, s in zip(b, [width,height,width,height])), outline=C["success"], width=3)
                    x, y = (b[0] + b[2]) / 2 * width, (b[1] + .14 * (b[3] - b[1])) * height
                    draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=C["success"])
                for side,color,label in [('left','#FF7DA7','E'),('right','#80C9FF','D')]:
                    point=state.get('eye_points',{}).get(side)
                    if config['eye_separate'] and point:
                        px,py=point[0]*width,point[1]*height
                        draw.ellipse((px-7,py-7,px+7,py+7),outline=color,width=3)
                        draw.text((px+8,py-8),label,fill=color,stroke_width=1,stroke_fill=C['background'])
            else:
                image = Image.new("RGB", (size, size), C["surface"])
                draw = ImageDraw.Draw(image)
                draw.text((size / 2, size / 2 + 55), "Aguardando imagem VR" if frame is None else "Previa desativada", fill=C["muted"], anchor="mm")
            w,h = image.size
            proj = state.get("projection", [-1,1,-1,1])
            cx, cy = -proj[0]/(proj[1]-proj[0])*w, -proj[2]/(proj[3]-proj[2])*h
            rx = math.tan(math.radians(config["focus_radius"])) * w / (proj[1]-proj[0])
            ry = math.tan(math.radians(config["focus_radius"])) * h / (proj[3]-proj[2])
            draw.ellipse((cx-rx, cy-ry, cx+rx, cy+ry), outline=C["primary"], width=1)
            draw.line((cx-8, cy, cx+8, cy), fill=C["primary"], width=2)
            draw.line((cx, cy-8, cx, cy+8), fill=C["primary"], width=2)
            self.photo = ctk.CTkImage(image, size=image.size)
            self.preview.configure(image=self.photo, text="")
        self.after(250, self.refresh)

    def close(self):
        self.engine.close()
        self.destroy()
