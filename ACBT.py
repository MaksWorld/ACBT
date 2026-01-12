import tkinter as tk
from tkinter import ttk, messagebox
import itertools

COLORS = {
    'bg': '#f8f9fa',  # Основной фон приложения
    'sidebar': '#e9ecef',  # Фон боковой панели
    'canvas': '#ffffff',  # Холст
    'input': '#4caf50',  # Зелёный для входов и активных проводов
    'output': '#f44336',  # Красный для выходов
    'not': '#ff9800',  # Оранжевый для NOT
    'gate': '#2196f3',  # Синий для логических вентилей
    'wire': '#bdbdbd',  # Серый для неактивных проводов
    'wire_active': '#4caf50',  # Зелёный для активных проводов
    'text': '#212529',  # Тёмный текст
    'button': '#6c757d',  # Серо-голубые кнопки
    'button_hover': '#5a6268',
    'select': '#0000A0',  # Светло-голубой при выделении
    'border': '#dee2e6'  # Цвет границ
}


class Gate:
    def __init__(self, typ, x, y):
        self.type = typ
        self.x, self.y = x, y
        self.value = False
        self.inputs = []
        self.width, self.height = 60, 40
        self.selected = False

    def compute(self):
        if self.type == 'IN':
            return self.value
        if self.type == 'OUT':
            return self.inputs[0] if self.inputs else False
        if not self.inputs:
            return False if self.type in ('AND', 'OR', 'XOR') else True
        ops = {
            'NOT': lambda: not self.inputs[0],
            'AND': lambda: all(self.inputs),
            'OR': lambda: any(self.inputs),
            'XOR': lambda: sum(self.inputs) % 2 == 1,
            'NAND': lambda: not all(self.inputs),
            'NOR': lambda: not any(self.inputs)
        }
        return ops.get(self.type, lambda: False)()

    def contains(self, x, y):
        return self.x <= x <= self.x + self.width and self.y <= y <= self.y + self.height

    def in_port(self):
        return (self.x, self.y + self.height // 2)

    def out_port(self):
        return (self.x + self.width, self.y + self.height // 2)


class Connection:
    def __init__(self, src, dst):
        self.src, self.dst = src, dst


class LogicSim:
    def __init__(self, root):
        self.root = root
        root.title("LogicCraft — Student Edition")
        root.geometry("1100x680")
        root.configure(bg=COLORS['bg'])
        self.setup_style()

        self.gates, self.connections = [], []
        self.drag_gate = self.connect_start = None
        self.connect_mode = False  # Теперь почти не используется

        self.build_ui()
        self.bind_keys()

    def setup_style(self):
        style = ttk.Style()
        style.theme_use('default')
        style.configure('TButton', font=('Segoe UI', 10), padding=4)
        style.map('TButton', background=[('active', COLORS['button_hover'])])

    def build_ui(self):
        main = tk.Frame(self.root, bg=COLORS['bg'])
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Sidebar
        sidebar = tk.Frame(main, bg=COLORS['sidebar'], width=160, relief='solid', bd=1,
                           highlightbackground=COLORS['border'])
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        sidebar.pack_propagate(False)

        # Gates section
        tk.Label(sidebar, text="🧩 Gates", bg=COLORS['sidebar'], fg=COLORS['text'], font=('Segoe UI', 11, 'bold')).pack(
            pady=(10, 6))
        gate_icons = {'IN': '', 'OUT': '', 'AND': '∧', 'OR': '∨', 'NOT': '¬', 'XOR': '⊕', 'NAND': '↑', 'NOR': '↓'}
        for typ, icon in gate_icons.items():
            btn = tk.Button(sidebar, text=f"{icon} {typ}", bg=COLORS['button'], fg='white',
                            font=('Segoe UI', 9, 'bold'),
                            relief='flat', cursor='hand2', command=lambda t=typ: self.add_gate(t))
            btn.pack(fill=tk.X, padx=8, pady=3)
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=COLORS['button_hover']))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg=COLORS['button']))

        # Tools section — без "Connect"
        tk.Label(sidebar, text="🛠 Tools", bg=COLORS['sidebar'], fg=COLORS['text'], font=('Segoe UI', 11, 'bold')).pack(
            pady=(12, 6))
        tools = [
            ('▶ Симуляция', self.simulate),
            ('📊 Таблица истинности', self.truth_table),
            ('🗑 Очистить поле', self.clear)
        ]
        for txt, cmd in tools:
            btn = tk.Button(sidebar, text=txt, bg='#adb5bd', fg=COLORS['text'], font=('Segoe UI', 9),
                            relief='flat', cursor='hand2', command=cmd)
            btn.pack(fill=tk.X, padx=8, pady=3)

        # Canvas area
        right = tk.Frame(main, bg=COLORS['bg'])
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        canvas_frame = tk.Frame(right, bg=COLORS['bg'], relief='solid', bd=1, highlightbackground=COLORS['border'])
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(canvas_frame, bg=COLORS['canvas'], scrollregion=(0, 0, 1800, 1200))
        v_scroll = ttk.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview)
        h_scroll = ttk.Scrollbar(canvas_frame, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.canvas.grid(row=0, column=0, sticky='nsew')
        v_scroll.grid(row=0, column=1, sticky='ns')
        h_scroll.grid(row=1, column=0, sticky='ew')
        canvas_frame.grid_rowconfigure(0, weight=1)
        canvas_frame.grid_columnconfigure(0, weight=1)

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", lambda _: setattr(self, 'drag_gate', None))
        self.canvas.bind("<Double-1>", self.on_dblclick)

        # Status bar
        self.status = tk.Label(self.root, text="Ready", bg='#e9ecef', fg='#6c757d', anchor='w', font=('Segoe UI', 9))
        self.status.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(0, 5))

    def bind_keys(self):
        binds = {
            '<Delete>': self.delete_selected,
            '<Escape>': self.cancel_conn,
            '<F5>': self.simulate
        }
        for k, f in binds.items():
            self.root.bind(k, lambda e, fn=f: fn())

    def add_gate(self, typ, x=300, y=200):
        self.gates.append(Gate(typ, x, y))
        self.redraw()
        self.status.config(text=f"Added {typ} gate")

    def redraw(self):
        self.canvas.delete("all")
        self.draw_grid()
        for conn in self.connections:
            sx, sy = conn.src.out_port()
            dx, dy = conn.dst.in_port()
            color = COLORS['wire_active'] if conn.src.value else COLORS['wire']
            self.canvas.create_line(sx, sy, dx, dy, fill=color, width=1.2)
        for gate in self.gates:
            self.draw_gate(gate)

    def draw_grid(self):
        for i in range(0, 1800, 30):
            self.canvas.create_line(i, 0, i, 1200, fill='#f1f3f5', width=1)
            self.canvas.create_line(0, i, 1800, i, fill='#f1f3f5', width=1)

    def draw_gate(self, g):
        x, y, w, h = g.x, g.y, g.width, g.height
        fill = COLORS['select'] if g.selected else COLORS.get(g.type.lower(), COLORS['gate'])
        outline = '#0d6efd' if g.selected else '#b2dffc'
        self.canvas.create_rectangle(x, y, x + w, y + h, fill=fill, outline=outline, width=2)
        self.canvas.create_text(x + w // 2, y + h // 2, text=g.type, fill='white', font=('Segoe UI', 9, 'bold'))
        if g.type in ('IN', 'OUT'):
            val = "1" if g.value else "0"
            col = COLORS['input'] if g.value else COLORS['output']
            self.canvas.create_text(x + w - 10, y + 10, text=val, fill=col, font=('Courier', 10, 'bold'))
        if g.type != 'IN':
            ix, iy = g.in_port()
            self.canvas.create_oval(ix - 4, iy - 4, ix + 4, iy + 4, fill=COLORS['output'], outline='#d32f2f', width=1)
        if g.type != 'OUT':
            ox, oy = g.out_port()
            self.canvas.create_oval(ox - 4, oy - 4, ox + 4, oy + 4, fill=COLORS['input'], outline='#2e7d32', width=1)

    def find_gate(self, x, y):
        return next((g for g in self.gates if g.contains(x, y)), None)

    def find_port(self, x, y):
        for g in self.gates:
            if g.type != 'IN':
                ix, iy = g.in_port()
                if abs(x - ix) < 10 and abs(y - iy) < 10:
                    return g, 'in'
            if g.type != 'OUT':
                ox, oy = g.out_port()
                if abs(x - ox) < 10 and abs(y - oy) < 10:
                    return g, 'out'
        return None, None

    def on_click(self, event):
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

        # Попытка соединения: если кликнули на порт
        gate, port = self.find_port(x, y)
        if gate:
            if port == 'out':
                self.connect_start = gate
                self.status.config(text="Click an INPUT to connect", fg='#ff9800')
                return
            elif port == 'in' and self.connect_start and gate != self.connect_start:
                self.connections.append(Connection(self.connect_start, gate))
                self.connect_start = None
                self.status.config(text="Connection created!", fg='#4caf50')
                self.redraw()
                return

        # Отмена соединения при клике мимо
        if self.connect_start:
            self.cancel_conn()
            return

        # Выбор элемента
        for g in self.gates:
            g.selected = False
        clicked = self.find_gate(x, y)
        if clicked:
            clicked.selected = True
            self.drag_gate = clicked
            self.drag_offset = (x - clicked.x, y - clicked.y)
            self.status.config(text=f"Selected: {clicked.type}")
        self.redraw()

    def on_drag(self, event):
        if self.drag_gate:
            x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
            self.drag_gate.x = max(0, x - self.drag_offset[0])
            self.drag_gate.y = max(0, y - self.drag_offset[1])
            self.redraw()

    def on_dblclick(self, event):
        gate = self.find_gate(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if gate and gate.type == 'IN':
            gate.value = not gate.value
            self.status.config(text=f"Input toggled to {int(gate.value)}")
            self.redraw()

    def simulate(self):
        for g in self.gates:
            if g.type != 'IN':
                g.inputs = []
        for c in self.connections:
            c.dst.inputs.append(c.src.compute())
        for g in self.gates:
            if g.type == 'OUT':
                g.value = g.compute()
        self.redraw()
        self.status.config(text="Simulation complete", fg='#4caf50')

    def truth_table(self):
        ins = [g for g in self.gates if g.type == 'IN']
        outs = [g for g in self.gates if g.type == 'OUT']
        if not ins:
            return messagebox.showwarning("No Inputs", "Add at least one input gate!")
        win = tk.Toplevel(self.root)
        win.title("Truth Table")
        win.geometry("600x400")
        win.configure(bg=COLORS['bg'])
        frame = tk.Frame(win, bg=COLORS['bg'])
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        cols = [f"I{i + 1}" for i in range(len(ins))] + [f"O{i + 1}" for i in range(len(outs))]
        tree = ttk.Treeview(frame, columns=cols, show='headings')
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=50, anchor='center')
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        for bits in itertools.product([False, True], repeat=len(ins)):
            for g, v in zip(ins, bits):
                g.value = v
            self.simulate()
            vals = [str(int(v)) for v in bits] + [str(int(g.value)) for g in outs]
            tree.insert('', 'end', values=vals)

    def clear(self):
        if messagebox.askyesno("Confirm", "Delete all gates and connections?"):
            self.gates.clear()
            self.connections.clear()
            self.connect_start = None
            self.status.config(text="Workspace cleared", fg='#f44336')
            self.redraw()

    def cancel_conn(self):
        self.connect_start = None
        self.status.config(text="Connection cancelled", fg='#f44336')

    def delete_selected(self):
        for g in self.gates[:]:
            if g.selected:
                self.connections = [c for c in self.connections if c.src != g and c.dst != g]
                self.gates.remove(g)
                self.status.config(text=f"Deleted {g.type} gate", fg='#f44336')
                break
        self.redraw()


if __name__ == "__main__":
    root = tk.Tk()
    LogicSim(root)
    root.mainloop()
