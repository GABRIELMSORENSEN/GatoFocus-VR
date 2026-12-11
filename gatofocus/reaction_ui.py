import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from .theme import COLORS as C, FONT
from .gestures import GESTURES, avatar_catalog, validate_mapping
from .expressions import EXPRESSIONS


class ReactionEditor(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.engine = parent.engine
        self.title("Gestos e expressões · GatoFocus")
        self.geometry("760x720")
        self.minsize(680, 620)
        self.configure(fg_color=C["background"])
        self.transient(parent)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(self, text="Expressões estimadas e gestos → seu avatar", font=(FONT,22,"bold"),
                     anchor="w").grid(row=0,column=0,padx=24,pady=(22,8),sticky="ew")
        ctk.CTkLabel(self, text="Escolha o avatar e o parâmetro que já controla cada expressão.\n"
                     "Os valores vêm do menu/Animator do avatar; o app não cria olhos de coração.",
                     wraplength=690,justify="left",anchor="w",text_color=C["muted"]).grid(row=1,column=0,padx=24,pady=(0,12),sticky="ew")
        body = ctk.CTkScrollableFrame(self,fg_color=C["surface"])
        body.grid(row=2,column=0,padx=24,sticky="nsew")
        body.grid_columnconfigure(0,weight=1)
        self.catalog = avatar_catalog()
        self.labels = {f"{a['name']} · {a['id'][-8:]}":a for a in self.catalog}
        self.avatar = tk.StringVar()
        ctk.CTkLabel(body,text="Avatar publicado (configuração OSC local)",anchor="w").grid(row=0,column=0,padx=12,sticky="ew")
        combo = ttk.Combobox(body,textvariable=self.avatar,values=list(self.labels),state="readonly",height=8,font=(FONT,12))
        combo.grid(row=1,column=0,padx=12,pady=(4,14),sticky="ew")
        combo.bind("<<ComboboxSelected>>",lambda _:self.load_avatar())
        self.rows = []
        for index,(key,label) in enumerate({**EXPRESSIONS, **GESTURES}.items()):
            row = ctk.CTkFrame(body,fg_color=C["raised"])
            row.grid(row=index+2,column=0,padx=10,pady=5,sticky="ew")
            row.grid_columnconfigure(0,weight=1)
            ctk.CTkLabel(row,text=label,font=(FONT,14,"bold"),anchor="w").grid(row=0,column=0,columnspan=3,padx=12,sticky="ew")
            parameter = tk.StringVar(value="Sem reação")
            select = ttk.Combobox(row,textvariable=parameter,values=["Sem reação"],height=8,font=(FONT,11))
            select.grid(row=1,column=0,columnspan=3,padx=12,pady=(0,8),sticky="ew")
            # Editable native combobox: typing filters the parameter catalog.
            select.bind("<KeyRelease>",lambda event, box=select, var=parameter:self.filter_parameters(box,var)
                        if event.keysym not in ('Up','Down','Return','Escape','Tab') else None)
            ctk.CTkLabel(row,text="Ativar / liberar",text_color=C["muted"]).grid(row=2,column=0,padx=12,sticky="w")
            on,off = tk.StringVar(value="1"),tk.StringVar(value="0")
            ctk.CTkEntry(row,textvariable=on,width=78).grid(row=2,column=1,padx=5,pady=(0,8))
            ctk.CTkEntry(row,textvariable=off,width=78).grid(row=2,column=2,padx=(5,12),pady=(0,8))
            self.rows.append((key,parameter,select,on,off))
        ctk.CTkLabel(body,text="Bool: 0/1 · Int: 0–255 · Float: −1 a 1.\n"
                     "Mão perto do rosto é proximidade na imagem, sem detecção de toque.\n"
                     "Se a porta 9001 estiver ocupada por outro app OSC, as reações aguardam.",
                     justify="left",wraplength=630,text_color=C["muted"]).grid(row=len(self.rows)+2,column=0,padx=12,pady=12,sticky="ew")
        self.message = ctk.CTkLabel(self,text="",wraplength=690,anchor="w",justify="left",text_color=C["warning"])
        self.message.grid(row=3,column=0,padx=24,pady=8,sticky="ew")
        footer = ctk.CTkFrame(self,fg_color="transparent")
        footer.grid(row=4,column=0,padx=24,pady=(0,20),sticky="ew")
        ctk.CTkButton(footer,text="Salvar e ativar reações",command=self.save,fg_color=C["primary"],
                     text_color=C["background"]).pack(side="right")
        ctk.CTkButton(footer,text="Desativar reações",command=self.disable,fg_color=C["raised"]).pack(side="left")
        selected = next((label for label,a in self.labels.items() if a["id"] == self.engine.config["reaction_avatar"]),None)
        self.avatar.set(selected or next(iter(self.labels),"Nenhum avatar encontrado"))
        self.load_avatar()
        self.bind("<Escape>",lambda _:self.destroy())

    def filter_parameters(self,box,var):
        avatar = self.labels.get(self.avatar.get())
        if avatar:
            needle = var.get().casefold()
            box.configure(values=["Sem reação"]+[p for p in avatar["parameters"] if needle in p.casefold()][:150])

    def load_avatar(self):
        avatar = self.labels.get(self.avatar.get())
        if not avatar:
            self.message.configure(text="Abra um avatar publicado com OSC ativado no VRChat e reabra este painel.")
            return
        maps = self.engine.config["reaction_maps"].get(avatar["id"],{})
        for key,var,box,on,off in self.rows:
            box.configure(values=["Sem reação"]+list(avatar["parameters"]))
            saved = maps.get(key,{})
            var.set(next((name for name,p in avatar["parameters"].items() if p["address"] == saved.get("address")),"Sem reação"))
            on.set(str(int(saved["on"])) if isinstance(saved.get("on"),bool) else str(saved.get("on",1)))
            off.set(str(int(saved["off"])) if isinstance(saved.get("off"),bool) else str(saved.get("off",0)))

    def save(self):
        avatar = self.labels.get(self.avatar.get())
        if not avatar:
            return
        try:
            maps = {}
            for key,var,_,on,off in self.rows:
                if var.get() == "Sem reação":
                    continue
                if var.get() not in avatar["parameters"]:
                    raise ValueError("Escolha um parâmetro existente na lista.")
                maps[key] = validate_mapping({**avatar["parameters"][var.get()],"on":on.get(),"off":off.get()})
            if not maps:
                raise ValueError("Configure ao menos uma reação antes de ativar.")
            all_maps = dict(self.engine.config["reaction_maps"])
            all_maps[avatar["id"]] = maps
            self.engine.update(reaction_maps=all_maps,reaction_avatar=avatar["id"],reactions=True,gestures=True)
            self.message.configure(text="Salvo. Ative OSC ou recarregue o avatar para confirmar sua identidade. Reações só usam este avatar.",text_color=C["success"])
        except (ValueError,OSError) as exc:
            self.message.configure(text=str(exc),text_color=C["warning"])

    def disable(self):
        self.engine.update(reactions=False)
        self.message.configure(text="Reações desativadas. O olhar continua disponível.",text_color=C["muted"])
