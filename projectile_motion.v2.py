"""高中物理實驗室｜飛行距離、時間與仰角"""

import math
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG, WHITE, NAVY, INK = "#e2eff1", "#ffffff", "#1a2332", "#18354a"
MUTED, DEEP_TEAL = "#435f70", "#155e65"
SEAFOAM, CREAM, GRID, PAPER, AXIS = "#a8dadc", "#f1faee", "#c9dcdf", "#eff7f7", "#859fa8"
BLUE, ORANGE = "#205e96", "#ac5128"
UI, MATH = "Microsoft JhengHei", "DejaVu Sans"


def fmt(v, p=4):
    return format(v if v else 0, f".{p}g")


def range_time(v0, g, deg):
    th = math.radians(deg)
    t = 2 * v0 * math.sin(th) / g
    return (0.0 if deg == 90 else v0 * math.cos(th) * t), t


def apply_theme(root):
    global UI, MATH
    avail = set(tkfont.families(root))
    UI = next(
        (f for f in ("Microsoft JhengHei", "Microsoft JhengHei UI", "PingFang TC", "Noto Sans CJK TC") if f in avail),
        tkfont.nametofont("TkDefaultFont").actual("family"),
    )
    if MATH not in avail:
        MATH = "Segoe UI" if "Segoe UI" in avail else UI
    root.configure(bg=BG)
    root.option_add("*Font", (UI, 10))
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", font=(UI, 10), foreground=INK, background=BG)
    st.configure("Section.TNotebook", background=PAPER, tabmargins=0)
    st.configure("Section.TNotebook.Tab", padding=(12, 4), font=(UI, 10, "bold"))
    st.map(
        "Section.TNotebook.Tab",
        background=[("selected", DEEP_TEAL), ("!selected", BG)],
        foreground=[("selected", WHITE), ("!selected", MUTED)],
    )
    st.configure("TButton", padding=(10, 5), borderwidth=0, background=BG, foreground=INK)
    st.map("TButton", background=[("active", SEAFOAM)], foreground=[("active", NAVY)])
    st.configure(
        "Primary.TButton",
        padding=(10, 5),
        borderwidth=0,
        background=DEEP_TEAL,
        foreground=WHITE,
    )
    st.map("Primary.TButton", background=[("active", NAVY)], foreground=[("active", WHITE)])
    st.configure("TEntry", padding=3, fieldbackground=WHITE, bordercolor=GRID)
    st.configure("TCombobox", padding=3, fieldbackground=WHITE)


class RangeAngleTab:
    def __init__(self, parent):
        self.root = parent.winfo_toplevel()
        self.t = self.vx0 = self.vy0 = self.g = self.speed = self.angle = 0.0
        self.end = self.landing = self.duration = 0.0
        self.timer = None
        self.running = False
        self.rate = 1.0
        self.last_tick = 0.0
        self.ready = False
        self.steps = []
        self.step_idx = 0
        self.fields = []

        outer = tk.Frame(parent, bg=BG, padx=12, pady=9)
        outer.pack(fill="both", expand=True)

        bar = tk.Frame(outer, bg=WHITE, padx=14, pady=10)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="實驗設定", bg=WHITE, fg=INK, font=(UI, 13, "bold")).grid(
            row=0, column=0, rowspan=2, sticky="w", padx=(0, 14)
        )

        specs = [
            ("重力加速度 g（m/s²）", "10"),
            ("初速 v₀（m/s）", "20"),
            ("仰角 θ（°）", "30"),
        ]
        for i, (label, default) in enumerate(specs, start=1):
            bar.columnconfigure(i, weight=1)
            tk.Label(bar, text=label, bg=WHITE, fg=MUTED).grid(row=0, column=i, sticky="w")
            var = tk.StringVar(value=default)
            ent = ttk.Entry(bar, textvariable=var, width=10, font=(UI, 11))
            ent.grid(row=1, column=i, sticky="ew", padx=(0, 10))
            ent.bind("<Return>", lambda _: self.apply())
            self.fields.append(var)

        ttk.Button(
            bar,
            text="計算並播放",
            style="Primary.TButton",
            command=self.apply,
        ).grid(row=1, column=len(specs) + 1, sticky="e")

        body = tk.Frame(outer, bg=WHITE)
        body.pack(fill="both", expand=True)
        plot_parent = self.build_subtabs(body)

        self.canvas = tk.Canvas(plot_parent, bg=WHITE, highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=(6, 4))
        self.canvas.bind("<Configure>", lambda _: self.draw())

        ctrl = tk.Frame(plot_parent, bg=PAPER, padx=10, pady=6)
        ctrl.pack(fill="x")
        top_ctrl = tk.Frame(ctrl, bg=PAPER)
        top_ctrl.pack(fill="x", pady=(0, 4))
        self.play_btn = ttk.Button(ctrl, text="播放", style="Primary.TButton", command=self.toggle)
        self.play_btn.pack(side="left")
        ttk.Button(ctrl, text="回到起點", command=self.reset).pack(side="left", padx=(6, 0))
        ttk.Button(ctrl, text="下一整秒", command=self.next_sec).pack(side="left", padx=6)
        tk.Label(ctrl, text="播放倍速", bg=PAPER, fg=INK).pack(side="left")
        self.rate_box = ttk.Combobox(ctrl, width=6, values=("0.25", "0.5", "1", "1.5", "2", "4", "8"))
        self.rate_box.set("1")
        self.rate_box.pack(side="left", padx=4)
        self.rate_box.bind("<<ComboboxSelected>>", self.change_rate)
        self.rate_box.bind("<Return>", self.change_rate)
        ttk.Button(ctrl, text="套用倍速", command=self.change_rate).pack(side="left")

        self.progress = tk.DoubleVar(value=0)
        ttk.Scale(
            top_ctrl, from_=0, to=1, variable=self.progress, orient="horizontal", command=self.seek
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.clock = tk.Label(top_ctrl, text="0.00 / 0.00 s", bg=PAPER, fg=INK, font=(MATH, 10, "bold"))
        self.clock.pack(side="right")

        msg_box = tk.Frame(outer, bg=PAPER, padx=12, pady=5)
        msg_box.pack(fill="x", pady=(6, 0))
        self.msg = tk.Label(msg_box, text="", bg=PAPER, fg=MUTED, anchor="w")
        self.msg.pack(fill="x")

        self.apply(autoplay=False)

    def build_subtabs(self, body):
        self.views = ttk.Notebook(body, style="Section.TNotebook")
        self.views.pack(fill="both", expand=True)
        visual = tk.Frame(self.views, bg=WHITE)
        lesson = tk.Frame(self.views, bg=WHITE, padx=14, pady=10)
        self.views.add(visual, text="運動畫面")
        self.views.add(lesson, text="公式推導")
        self.views.bind(
            "<<NotebookTabChanged>>", lambda _: self.pause() if self.views.index("current") == 1 else None
        )

        aside = tk.Frame(visual, width=250, bg=PAPER, padx=10, pady=10)
        aside.pack(side="right", fill="y", padx=(0, 10), pady=8)
        aside.pack_propagate(False)
        tk.Label(aside, text="仰角關係圖", bg=PAPER, fg=INK, font=(UI, 12, "bold")).pack(
            anchor="w", pady=(0, 6)
        )
        self.curves = tk.Canvas(aside, height=176, width=1, bg=WHITE, highlightthickness=0)
        self.curves.pack(fill="x")
        self.curves.bind("<Configure>", lambda _: self.draw_curves())

        nav = tk.Frame(lesson, bg=WHITE)
        nav.pack(fill="x", pady=(0, 8))
        self.step_lbl = tk.Label(nav, text="", bg=WHITE, fg=DEEP_TEAL, font=(UI, 14, "bold"))
        self.step_lbl.pack(side="left")
        self.next_b = ttk.Button(
            nav, text="下一步", style="Primary.TButton", command=lambda: self.move_step(1)
        )
        self.next_b.pack(side="right")
        self.back_b = ttk.Button(nav, text="上一步", command=lambda: self.move_step(-1))
        self.back_b.pack(side="right", padx=6)

        card = tk.Frame(lesson, bg=PAPER, padx=14, pady=12)
        card.pack(fill="both", expand=True)
        self.step_title = tk.Label(card, text="", bg=PAPER, fg=INK, font=(UI, 17, "bold"), anchor="w")
        self.step_title.pack(fill="x", pady=(0, 8))
        self.step_formula = tk.Label(
            card,
            text="",
            bg=WHITE,
            fg=DEEP_TEAL,
            font=(UI, 13, "bold"),
            padx=12,
            pady=8,
            anchor="w",
            justify="left",
        )
        self.step_formula.pack(fill="x", pady=(0, 10))
        self.step_desc = tk.Label(
            card, text="", bg=PAPER, fg=INK, font=(UI, 12), anchor="nw", justify="left", wraplength=780
        )
        self.step_desc.pack(fill="both", expand=True)
        return visual

    def move_step(self, d):
        if not self.steps:
            return
        self.step_idx = max(0, min(self.step_idx + d, len(self.steps) - 1))
        title, formula, desc = self.steps[self.step_idx]
        self.step_lbl.config(text=f"{self.step_idx + 1} / {len(self.steps)} 公式推導")
        self.step_title.config(text=title)
        self.step_formula.config(text=formula)
        self.step_desc.config(text=desc)
        self.back_b.state(["disabled" if self.step_idx == 0 else "!disabled"])
        self.next_b.state(["disabled" if self.step_idx == len(self.steps) - 1 else "!disabled"])

    def read_vals(self, limits):
        vals = []
        for var, (name, lo, hi) in zip(self.fields, limits):
            try:
                v = float(var.get())
                if not math.isfinite(v) or not lo <= v <= hi:
                    raise ValueError
            except ValueError:
                self.msg.config(text=f"「{name}」請輸入 {lo:g}～{hi:g} 的數字。", fg="#a73032")
                return None
            vals.append(v)
        self.msg.config(fg=MUTED)
        return vals

    def apply(self, autoplay=True):
        self.pause()
        vals = self.read_vals([("g", 0.01, 100), ("初速", 0.01, 300), ("仰角", 0, 90)])
        if not vals:
            return

        self.g, self.speed, self.angle = vals
        dist, t = range_time(self.speed, self.g, self.angle)
        th = math.radians(self.angle)
        self.vx0 = 0.0 if self.angle == 90 else self.speed * math.cos(th)
        self.vy0 = self.speed * math.sin(th)
        self.landing = 2 * self.vy0 / self.g
        self.end = self.duration = t
        self.step_idx = 0
        self.steps = [
            ("分量拆解", f"uₓ ≈ {fmt(self.vx0)} m/s,  uᵧ ≈ {fmt(self.vy0)} m/s", "水平與鉛直初速分別為 v₀ cos θ 與 v₀ sin θ。"),
            (
                "飛行時間與射程",
                f"T ≈ {fmt(t)} s,  R ≈ {fmt(dist)} m",
                f"最高點時間 {fmt(t / 2)} s；45° 最大射程為 {fmt(self.speed**2 / self.g)} m。",
            ),
        ]
        self.move_step(0)
        self.ready = True
        self.reset()
        self.draw_curves()
        if autoplay:
            self.play()

    def draw_curves(self):
        if not self.ready or self.curves.winfo_width() < 100:
            return
        c = self.curves
        c.delete("all")
        l, r = 42, c.winfo_width() - 14
        for row, (name, mx, col) in enumerate(
            (("射程 R（m）", self.speed**2 / self.g, BLUE), ("時間 T（s）", 2 * self.speed / self.g, ORANGE))
        ):
            top, bot = 26 + 86 * row, 64 + 86 * row
            c.create_text(8, top - 15, anchor="w", text=name, fill=col, font=(UI, 10, "bold"))
            c.create_line(l, top, l, bot, r, bot, fill=AXIS)
            pts = [
                (l + (r - l) * deg / 90, bot - (bot - top) * range_time(self.speed, self.g, deg)[row] / mx)
                for deg in range(91)
            ]
            c.create_line(*pts, fill=col, width=2)
            xx, yy = pts[int(round(self.angle))]
            c.create_oval(xx - 4, yy - 4, xx + 4, yy + 4, fill=col, outline=WHITE)

    def state(self, t):
        return (
            self.vx0 * t,
            max(0.0, t * (self.vy0 - 0.5 * self.g * t)),
            self.vx0,
            self.vy0 - self.g * t,
            0.0,
            -self.g,
        )

    def pause(self):
        self.running = False
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.play_btn.config(text="播放")

    def reset(self):
        self.pause()
        self.show_time(0.0)

    def next_sec(self):
        if self.ready:
            self.pause()
            self.show_time(min(self.end, math.floor(self.t) + 1.0))

    def play(self):
        self.views.select(0)
        if not self.ready or self.end == 0:
            return
        if self.t >= self.end:
            self.show_time(0.0)
        self.running = True
        self.play_btn.config(text="暫停")
        self.last_tick = time.perf_counter()
        self.tick()

    def toggle(self):
        self.pause() if self.running else self.play()

    def change_rate(self, _=None):
        try:
            r = float(self.rate_box.get().strip())
            if not math.isfinite(r) or r <= 0:
                raise ValueError
        except ValueError:
            self.rate_box.set(str(self.rate))
            self.msg.config(text=f"倍速須為正數，目前維持 {fmt(self.rate)} 倍。", fg="#a73032")
            return "break"
        self.msg.config(fg=MUTED)
        if self.running:
            self.advance()
        self.rate = r
        return "break"

    def advance(self):
        now = time.perf_counter()
        elapsed = max(0.0, now - self.last_tick)
        self.last_tick = now
        self.show_time(min(self.t + elapsed * self.rate, self.end))

    def tick(self):
        self.timer = None
        self.advance()
        if self.t >= self.end:
            self.pause()
        else:
            self.timer = self.root.after(25, self.tick)

    def seek(self, frac):
        if self.ready:
            self.pause()
            self.show_time(float(frac) * self.end)

    def show_time(self, t):
        if not self.ready:
            return
        self.t = t
        self.progress.set(t / self.end if self.end else 0)
        self.clock.config(text=f"{t:.3f} / {fmt(self.end)} s")
        if t >= self.landing:
            txt = "已落地（顯示著地前一瞬間狀態）。"
        else:
            txt = "向右、向上為正方向；可拖曳時間軸或按「下一整秒」觀察。"
        self.msg.config(text=txt)
        self.draw()

    def txt(self, x, y, s, anchor="w", col=INK, sz=10, bold=False):
        self.canvas.create_text(x, y, text=s, anchor=anchor, fill=col, font=(UI, sz, "bold" if bold else "normal"))

    def draw(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w < 100 or h < 100 or not self.ready:
            return
        self.canvas.delete("all")
        split = int(h * 0.54)
        cur = self.state(self.t)
        samples = [(self.t * i / 100, self.state(self.t * i / 100)) for i in range(101)]

        self.canvas.create_rectangle(12, 10, w - 12, split - 4, fill=PAPER, outline="")
        self.txt(22, 24, "球的運行軌跡", sz=13, bold=True)
        self.txt(22, 45, f"x = {fmt(cur[0])} m", col=BLUE, sz=10, bold=True)
        self.txt(135, 45, f"y = {fmt(cur[1])} m", col=ORANGE, sz=10, bold=True)
        self.txt(w - 22, 24, "虛線：預測 實線：已走過", "e", MUTED, 9)

        l, r, top, bot = 68, w - 28, 68, split - 34
        dist = self.state(self.end)[0]
        peak = self.state(min(self.end, self.vy0 / self.g))[1]
        span = abs(dist)
        scales = [s for s in ((r - l) / span if span else 0, (bot - top) / peak if peak > 0 else 0) if s > 0]
        scale = min(scales) * 0.92 if scales else 50
        origin = r if dist < 0 else l
        pt = lambda st: (origin + st[0] * scale, bot - st[1] * scale)

        self.canvas.create_line(origin, top, origin, bot, fill=AXIS)
        self.canvas.create_line(l, bot, r, bot, fill=AXIS)
        if self.end > 0:
            self.canvas.create_line(
                *[pt(self.state(self.end * i / 100)) for i in range(101)], fill=AXIS, width=2, dash=(4, 5)
            )
        if self.t > 0:
            self.canvas.create_line(*[pt(st) for _, st in samples], fill=DEEP_TEAL, width=3)
        bx, by = pt(cur)
        self.canvas.create_oval(bx - 8, by - 8, bx + 8, by + 8, fill=ORANGE, outline=WHITE, width