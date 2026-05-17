#!/usr/bin/env python3
"""
桌面宠物 - 刘亦菲 Q版形象
漂浮在所有窗口之上，丰富动态动画，健康提醒
用法: python desktop_pet.py
依赖: 仅需 Python 标准库 (tkinter)
"""

import tkinter as tk
import math
import random
import time

# ─── 窗口 ────────────────────────────────────────────────────
WIN_W, WIN_H = 260, 360
BG = "#FF00FF"
FPS = 30

# ─── 配色表 ──────────────────────────────────────────────────
C = {
    "skin":       "#FFE0BD",
    "skin_sh":    "#F5CFA0",
    "skin_lt":    "#FFF0E0",
    "hair":       "#1A1A2E",
    "hair_dk":    "#0F0F1A",
    "hair_hi":    "#2D2D44",
    "dress":      "#D6EAF8",
    "dress_dk":   "#A9CCE3",
    "dress_lt":   "#EBF5FB",
    "dress_belt": "#85C1E9",
    "ribbon":     "#F1948A",
    "ribbon_dk":  "#E74C3C",
    "eye_w":      "#FFFFFF",
    "eye_iris":   "#3D2B1F",
    "eye_hi":     "#FFFFFF",
    "eye_lash":   "#1A1A1A",
    "eyebrow":    "#2C1810",
    "nose":       "#F0C0A0",
    "lip":        "#E8907C",
    "lip_lt":     "#F4B8A8",
    "blush":      "#FFB6C1",
    "shoe":       "#1A1A2E",
    "gold":       "#FFD700",
    "white":      "#FFFFFF",
    "shadow":     "#888888",
}

# ─── 提醒文案 ────────────────────────────────────────────────
MSG = {
    "water": [
        "该喝水啦~ 保持水润很重要哦",
        "来杯水吧~ 皮肤会更好的",
        "喝水时间到！咕噜咕噜~",
        "多喝水，皮肤水当当~",
        "一杯温水，养出好气色~",
    ],
    "rest": [
        "休息一下眼睛吧~ 看看远处",
        "20-20-20 法则，远眺 20 秒~",
        "闭眼休息一会儿~ 眼睛很重要",
        "转转眼珠，放松一下吧~",
        "别盯着屏幕太久哦~",
    ],
    "exercise": [
        "站起来活动一下！伸伸腰~",
        "久坐不好，动一动吧~",
        "来个拉伸，身体会感谢你的",
        "扭扭脖子动动肩~ 舒服~",
        "活动筋骨，元气满满~",
    ],
}

# ─── 随机台词 (idle 状态偶尔冒出) ──────────────────────────
IDLE_LINES = [
    "今天天气真好呢~",
    "工作加油呀~",
    "想吃小龙虾了...",
    "记得喝水哦~",
    "你看起来有点累呢",
    "要不要休息一下？",
    "中午吃什么好呢...",
    "生活要有仪式感~",
    "认真工作，好好生活",
    "今天也要元气满满！",
]


# ═══════════════════════════════════════════════════════════════
class DesktopPet:
    """刘亦菲 Q版桌面宠物"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DesktopPet - Yifei")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=BG)
        try:
            self.root.attributes("-transparentcolor", BG)
        except tk.TclError:
            pass

        self.cv = tk.Canvas(self.root, width=WIN_W, height=WIN_H,
                            bg=BG, highlightthickness=0)
        self.cv.pack()

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.x, self.y = sw - 310, sh - 420
        self.root.geometry(f"+{self.x}+{self.y}")

        # ── 核心状态 ──
        self.tick = 0
        self.state = "idle"
        self.state_t = 0
        self.mood = 75.0
        self.last_act = time.time()

        # ── 眨眼 ──
        self.blink_cd = random.randint(80, 220)
        self.blinking = False
        self.blink_f = 0

        # ── 拖拽 ──
        self._drag = None

        # ── 粒子 ──
        self.particles: list[dict] = []

        # ── 气泡 ──
        self.bubble_txt = ""
        self.bubble_t = 0

        # ── 鼠标位置 (瞳孔追踪) ──
        self.mx, self.my = WIN_W // 2, 0

        # ── 预生成头发丝 ──
        self.hair_strands = self._gen_hair_strands()

        # ── 提醒 ──
        now = time.time()
        self.reminders = {
            "water":    {"cd": 45 * 60, "last": now, "on": True},
            "rest":     {"cd": 60 * 60, "last": now, "on": True},
            "exercise": {"cd": 90 * 60, "last": now, "on": True},
        }

        # ── 闲逛 ──
        self.wander_cd = random.randint(500, 1000)
        # ── 随机台词 ──
        self.idle_talk_cd = random.randint(400, 800)

        # ── 绑定事件 ──
        self.cv.bind("<ButtonPress-1>",   self._press)
        self.cv.bind("<B1-Motion>",       self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Double-Button-1>", self._dblclick)
        self.cv.bind("<ButtonPress-3>",   self._rclick)
        self.cv.bind("<Motion>",          self._hover)

        self._build_menu()
        self._loop()
        self._remind_loop()

    # ─────────────────────────────────────────────────────────
    #  预生成
    # ─────────────────────────────────────────────────────────
    def _gen_hair_strands(self):
        """预生成长发发丝参数 (避免每帧 random 闪烁)"""
        strands = []
        # 左侧长发
        for _ in range(18):
            strands.append({
                "side": "left",
                "ox": random.uniform(-44, -32),
                "oy": random.uniform(-8, 5),
                "ex": random.uniform(-52, -35),
                "ey": random.uniform(75, 110),
                "w": random.uniform(1, 2.5),
                "phase": random.uniform(0, 2 * math.pi),
            })
        # 右侧长发
        for _ in range(18):
            strands.append({
                "side": "right",
                "ox": random.uniform(32, 44),
                "oy": random.uniform(-8, 5),
                "ex": random.uniform(35, 52),
                "ey": random.uniform(75, 110),
                "w": random.uniform(1, 2.5),
                "phase": random.uniform(0, 2 * math.pi),
            })
        # 后面散落发丝
        for _ in range(12):
            strands.append({
                "side": "back",
                "ox": random.uniform(-30, 30),
                "oy": random.uniform(-5, 10),
                "ex": random.uniform(-55, 55),
                "ey": random.uniform(60, 95),
                "w": random.uniform(0.8, 1.8),
                "phase": random.uniform(0, 2 * math.pi),
            })
        return strands

    # ─────────────────────────────────────────────────────────
    #  右键菜单
    # ─────────────────────────────────────────────────────────
    def _build_menu(self):
        self.popup = tk.Menu(self.root, tearoff=0,
                             font=("Microsoft YaHei", 10))
        # 动作子菜单
        act_sub = tk.Menu(self.popup, tearoff=0,
                          font=("Microsoft YaHei", 10))
        actions = [
            ("💃 跳舞",     "dance"),
            ("📖 看书",     "read"),
            ("🥤 喝水",     "drink"),
            ("📱 看手机",   "phone"),
            ("🤔 思考",     "think"),
            ("🙏 鞠躬",     "bow"),
            ("👏 拍手",     "clap"),
            ("😎 摆pose",   "pose"),
        ]
        for label, act in actions:
            act_sub.add_command(
                label=label,
                command=lambda a=act: self._do_action(a),
            )
        self.popup.add_cascade(label="🎭 触发动作", menu=act_sub)

        # 提醒子菜单
        rem_sub = tk.Menu(self.popup, tearoff=0,
                          font=("Microsoft YaHei", 10))
        labels = {"water": "喝水提醒", "rest": "休息提醒",
                  "exercise": "活动提醒"}
        icons = {"water": "💧", "rest": "👁️", "exercise": "🤸"}
        self._rv = {}
        for k, info in self.reminders.items():
            v = tk.BooleanVar(value=info["on"])
            self._rv[k] = v
            mins = info["cd"] // 60
            rem_sub.add_checkbutton(
                label=f'{icons[k]} {labels[k]} (每{mins}分钟)',
                variable=v,
                command=lambda kk=k: self._toggle_rem(kk),
            )
        self.popup.add_cascade(label="⏰ 提醒设置", menu=rem_sub)
        self.popup.add_separator()

        self.popup.add_command(label="💖 打招呼",
                               command=self._pet_menu)
        self.popup.add_command(label="📊 查看状态",
                               command=self._status)
        self.popup.add_separator()
        self.popup.add_command(label="❌ 退出",
                               command=self.root.quit)

    def _toggle_rem(self, k):
        self.reminders[k]["on"] = self._rv[k].get()

    def _do_action(self, action):
        durations = {
            "dance": 120, "read": 150, "drink": 100,
            "phone": 120, "think": 90, "bow": 70,
            "clap": 80, "pose": 90,
        }
        self._set_state(action, durations.get(action, 80))

    def _pet_menu(self):
        self._set_state("wave", 80)
        self.mood = min(100, self.mood + 12)
        self._spawn_particles("heart", 5)
        self._bubble("你好呀~ 今天也要开心哦 💕", 200)

    def _status(self):
        bar = "█" * int(self.mood / 10) + "░" * (10 - int(self.mood / 10))
        names = {
            "idle": "发呆", "wave": "挥手", "happy": "开心",
            "sleep": "睡觉", "walk": "走路", "dance": "跳舞",
            "stretch": "伸懒腰", "look": "四处看", "read": "看书",
            "drink": "喝水", "phone": "看手机", "think": "思考",
            "bow": "鞠躬", "clap": "拍手", "pose": "摆pose",
        }
        sec = int(time.time() - self.last_act)
        self._bubble(
            f"🌸 亦菲状态面板\n"
            f"心情: {bar} {self.mood:.0f}%\n"
            f"状态: {names.get(self.state, self.state)}\n"
            f"互动: {sec // 60}分{sec % 60}秒前",
            240,
        )

    # ─────────────────────────────────────────────────────────
    #  事件处理
    # ─────────────────────────────────────────────────────────
    def _hover(self, e):
        self.mx, self.my = e.x, e.y

    def _press(self, e):
        self._drag = (e.x_root - self.x, e.y_root - self.y)
        self.last_act = time.time()
        if 30 < e.x < WIN_W - 30 and 30 < e.y < WIN_H - 30:
            self.mood = min(100, self.mood + 5)
            if self.state not in ("sleep", "dance", "read", "drink",
                                   "phone", "think", "bow", "clap", "pose"):
                self._set_state("happy", 40)
                self._spawn_particles("heart", 3)

    def _motion(self, e):
        if self._drag:
            self.x = e.x_root - self._drag[0]
            self.y = e.y_root - self._drag[1]
            self.root.geometry(f"+{self.x}+{self.y}")
            if self.state == "idle" or self.state == "happy":
                self._set_state("walk", 0)

    def _release(self, _):
        self._drag = None
        if self.state == "walk":
            self._set_state("idle", 0)

    def _dblclick(self, e):
        self.last_act = time.time()
        self.mood = min(100, self.mood + 10)
        self._set_state("dance", 120)
        self._spawn_particles("heart", 10)
        self._spawn_particles("star", 6)
        self._bubble("一起跳舞吧~ 💃", 180)

    def _rclick(self, e):
        try:
            self.popup.tk_popup(e.x_root, e.y_root)
        finally:
            self.popup.grab_release()

    # ─────────────────────────────────────────────────────────
    #  状态机
    # ─────────────────────────────────────────────────────────
    def _set_state(self, s, t):
        if s in ("walk",) and self.state == s:
            return
        self.state, self.state_t = s, max(t, 0)

    def _update_state(self):
        self.state_t = max(0, self.state_t - 1)

        # 眨眼
        if self.state not in ("sleep",):
            self.blink_cd -= 1
            if self.blink_cd <= 0 and not self.blinking:
                self.blinking, self.blink_f = True, 0
            if self.blinking:
                self.blink_f += 1
                if self.blink_f >= 8:
                    self.blinking = False
                    self.blink_cd = random.randint(100, 280)

        # 自动结束动作
        timed_states = ("wave", "happy", "dance", "read", "drink",
                        "phone", "think", "bow", "clap", "pose",
                        "stretch", "look")
        if self.state_t <= 0 and self.state in timed_states:
            self.state = "idle"

        # 无互动 -> 睡觉
        idle_s = time.time() - self.last_act
        if idle_s > 120 and self.state == "idle":
            self.state = "sleep"
        elif idle_s < 3 and self.state == "sleep":
            self.state = "idle"

        # 心情衰减
        self.mood = max(0, self.mood - 0.012)

        # 随机动作
        if self.state == "idle":
            r = random.random()
            if r < 0.005:
                self._set_state("stretch", 55)
            elif r < 0.01:
                self._set_state("look", 70)
            elif r < 0.013:
                self._set_state("think", 80)

            # 随机闲逛
            self.wander_cd -= 1
            if self.wander_cd <= 0:
                self.wander_cd = random.randint(800, 2000)
                self._wander()

            # 随机冒台词
            self.idle_talk_cd -= 1
            if self.idle_talk_cd <= 0:
                self.idle_talk_cd = random.randint(500, 1000)
                self._bubble(random.choice(IDLE_LINES), 180)

    def _wander(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        tx = random.randint(80, sw - 340)
        ty = random.randint(80, sh - 420)
        steps = random.randint(80, 160)
        dx = (tx - self.x) / steps
        dy = (ty - self.y) / steps
        self._set_state("walk", steps)

        def step(i):
            if i >= steps or self.state != "walk":
                self._set_state("idle", 0)
                return
            self.x += dx
            self.y += dy
            self.root.geometry(f"+{int(self.x)}+{int(self.y)}")
            self.root.after(int(1000 / FPS), step, i + 1)
        step(0)

    # ─────────────────────────────────────────────────────────
    #  粒子系统
    # ─────────────────────────────────────────────────────────
    def _spawn_particles(self, ptype, n):
        cx = WIN_W // 2
        for _ in range(n):
            p = {
                "type": ptype,
                "x": cx + random.randint(-30, 30),
                "y": 100 + random.randint(-20, 10),
                "vx": random.uniform(-1.5, 1.5),
                "vy": random.uniform(-3, -0.5),
                "life": random.randint(30, 60),
                "sz": random.uniform(8, 16),
                "rot": random.uniform(0, 360),
                "rot_v": random.uniform(-5, 5),
            }
            if ptype == "star":
                p["color"] = random.choice(["#FFD700", "#FFA500", "#FF6347"])
            elif ptype == "note":
                p["vy"] = random.uniform(-2, -1)
                p["vx"] = random.uniform(0.5, 2)
                p["life"] = random.randint(40, 70)
            self.particles.append(p)

    def _update_particles(self):
        alive = []
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            if p["type"] == "heart":
                p["vy"] -= 0.04
            elif p["type"] == "star":
                p["vy"] -= 0.02
                p["rot"] += p["rot_v"]
            elif p["type"] == "note":
                p["vx"] += 0.01
            p["life"] -= 1
            p["sz"] += 0.08
            if p["life"] > 0:
                alive.append(p)
        self.particles = alive

    def _draw_heart(self, x, y, sz):
        s = sz / 12
        pts = []
        for d in range(0, 360, 8):
            rad = math.radians(d)
            hx = s * 16 * math.sin(rad) ** 3
            hy = -s * (13 * math.cos(rad) - 5 * math.cos(2 * rad)
                       - 2 * math.cos(3 * rad) - math.cos(4 * rad))
            pts.extend([x + hx, y + hy])
        if len(pts) >= 6:
            self.cv.create_polygon(*pts, fill="#FF69B4",
                                   outline="#FF1493", smooth=True, width=1)

    def _draw_star(self, x, y, sz, rot):
        pts = []
        for i in range(10):
            a = math.radians(rot + i * 36)
            r = sz if i % 2 == 0 else sz * 0.4
            pts.extend([x + r * math.cos(a), y + r * math.sin(a)])
        self.cv.create_polygon(*pts, fill="#FFD700",
                               outline="#FFA500", width=1)

    def _draw_note(self, x, y, sz):
        self.cv.create_text(x, y, text="♪",
                            font=("Arial", int(sz * 1.5)), fill="#9B59B6")

    # ─────────────────────────────────────────────────────────
    #  提醒
    # ─────────────────────────────────────────────────────────
    def _remind_loop(self):
        now = time.time()
        for k, r in self.reminders.items():
            if r["on"] and now - r["last"] >= r["cd"]:
                icon = {"water": "💧", "rest": "👁️", "exercise": "🤸"}[k]
                text = f"{icon} {random.choice(MSG[k])}"
                self._bubble(text, 360)
                self._set_state(k, 80)
                r["last"] = now
        self.root.after(30000, self._remind_loop)

    def _bubble(self, text, frames=180):
        self.bubble_txt, self.bubble_t = text, frames

    # ═══════════════════════════════════════════════════════════
    #  绘 制 系 统
    # ═══════════════════════════════════════════════════════════

    def _draw(self):
        cv = self.cv
        cv.delete("all")
        t = self.tick
        cx = WIN_W // 2

        # ── 计算动画参数 ──
        bob, tilt, lean = self._anim_params(t)
        bcy = 190 + bob          # 身体中心 y
        hcy = bcy - 70           # 头部中心 y

        # ── 影子 ──
        cv.create_oval(cx - 42, 310, cx + 42, 322,
                        fill=C["shadow"], outline="", stipple="gray25")

        # ── 后发层 (长发在身体后面) ──
        self._draw_hair_back(cx, hcy, t)

        # ── 裙子/身体 ──
        self._draw_dress(cx, bcy, t)

        # ── 手臂 & 道具 ──
        self._draw_arms(cx, bcy, hcy, t)

        # ── 腿 & 鞋子 ──
        self._draw_legs(cx, bcy, t)

        # ── 头部 (皮肤) ──
        self._draw_head(cx, hcy, t)

        # ── 脸部五官 ──
        self._draw_face(cx, hcy, t)

        # ── 前发层 (刘海 + 侧发) ──
        self._draw_hair_front(cx, hcy, t)

        # ── 发饰 ──
        self._draw_hair_accessory(cx, hcy, t)

        # ── 状态特效 ──
        if self.state == "sleep":
            self._draw_zzz(cx + 48, hcy - 35, t)
        if self.state == "think":
            self._draw_think_dots(cx + 38, hcy - 40, t)
        if self.state == "dance":
            if t % 15 == 0:
                self._spawn_particles("note", 1)

        # ── 粒子 ──
        for p in self.particles:
            if p["type"] == "heart":
                self._draw_heart(p["x"], p["y"], p["sz"])
            elif p["type"] == "star":
                self._draw_star(p["x"], p["y"], p["sz"], p["rot"])
            elif p["type"] == "note":
                self._draw_note(p["x"], p["y"], p["sz"])

        # ── 气泡 ──
        if self.bubble_t > 0:
            self._draw_bubble()

    # ── 动画参数 ─────────────────────────────────────────────
    def _anim_params(self, t):
        bob = 0
        tilt = 0
        lean = 0

        if self.state == "idle":
            bob = math.sin(t * 0.04) * 2
            tilt = math.sin(t * 0.03) * 1
        elif self.state == "sleep":
            bob = math.sin(t * 0.025) * 1.5
            tilt = 8
        elif self.state == "happy":
            bob = math.sin(t * 0.2) * 8
            tilt = math.sin(t * 0.15) * 5
        elif self.state == "dance":
            bob = abs(math.sin(t * 0.15)) * 12
            lean = math.sin(t * 0.1) * 8
            tilt = math.sin(t * 0.12) * 6
        elif self.state == "wave":
            bob = math.sin(t * 0.1) * 3
        elif self.state == "read":
            bob = math.sin(t * 0.05) * 1.5
            tilt = -5
        elif self.state == "drink":
            p = self.state_t / 100
            bob = -3 * math.sin(p * math.pi * 4)
            tilt = math.sin(p * math.pi * 2) * 3
        elif self.state == "phone":
            bob = math.sin(t * 0.06) * 1.5
            tilt = -10
        elif self.state == "think":
            bob = math.sin(t * 0.04) * 1
            tilt = 8
        elif self.state == "bow":
            p = 1 - self.state_t / 70
            bow_deg = 20 * math.sin(min(p * 2, 1) * math.pi)
            tilt = bow_deg
            bob = -5 * math.sin(min(p * 2, 1) * math.pi)
        elif self.state == "clap":
            bob = abs(math.sin(t * 0.2)) * 3
        elif self.state == "pose":
            bob = math.sin(t * 0.08) * 2
            lean = -10
            tilt = -5
        elif self.state == "stretch":
            p = 1 - self.state_t / 55
            bob = -15 * math.sin(min(p * 2, 1) * math.pi)
        elif self.state == "walk":
            bob = abs(math.sin(t * 0.15)) * 4
        elif self.state == "look":
            tilt = math.sin(self.state_t / 70 * math.pi * 2) * 10

        return bob, tilt, lean

    # ── 后发层 (长发) ───────────────────────────────────────
    def _draw_hair_back(self, cx, hcy, t):
        cv = self.cv
        sway = math.sin(t * 0.03) * 4

        # 主发块 - 左右两侧长发
        for side in (-1, 1):
            # 大块长发
            top_x = cx + side * 42
            mid_x = cx + side * (48 + sway * side * 0.5)
            bot_x = cx + side * (40 + sway * side * 0.8)
            cv.create_polygon(
                cx + side * 10, hcy - 40,
                top_x, hcy - 20,
                mid_x, hcy + 35,
                bot_x, hcy + 80,
                cx + side * 25, hcy + 85,
                cx + side * 20, hcy + 20,
                cx + side * 15, hcy - 30,
                fill=C["hair"], outline="", smooth=True,
            )
            # 高光
            cv.create_polygon(
                cx + side * 18, hcy - 25,
                cx + side * 38, hcy - 10,
                cx + side * 42 + sway * side * 0.3, hcy + 30,
                cx + side * 35, hcy + 50,
                cx + side * 22, hcy + 25,
                fill=C["hair_hi"], outline="", smooth=True,
            )

        # 后脑勺发块
        cv.create_oval(cx - 52, hcy - 52, cx + 52, hcy + 5,
                        fill=C["hair"], outline="")

        # 发丝 (预生成)
        for s in self.hair_strands:
            if s["side"] == "back":
                continue
            sx = cx + s["ox"]
            sy = hcy + s["oy"]
            ex_off = s["ex"]
            ey_off = s["ey"]
            wave = math.sin(t * 0.04 + s["phase"]) * 3
            cv.create_line(
                sx, sy,
                sx + ex_off + wave, sy + ey_off,
                fill=C["hair_dk"], width=s["w"],
            )

    # ── 裙子/身体 ──────────────────────────────────────────
    def _draw_dress(self, cx, bcy, t):
        cv = self.cv
        # 肩膀 + 上身
        cv.create_polygon(
            cx - 22, bcy - 52,    # 左肩
            cx + 22, bcy - 52,    # 右肩
            cx + 30, bcy + 5,     # 右腰
            cx + 55, bcy + 50,    # 右裙摆
            cx + 45, bcy + 65,    # 右下
            cx - 45, bcy + 65,    # 左下
            cx - 55, bcy + 50,    # 左裙摆
            cx - 30, bcy + 5,     # 左腰
            fill=C["dress"], outline=C["dress_dk"], width=1,
            smooth=True,
        )

        # 裙子褶皱
        for dx in (-20, 0, 20):
            cv.create_line(
                cx + dx, bcy + 5,
                cx + dx + dx * 0.3, bcy + 58,
                fill=C["dress_dk"], width=1, dash=(3, 4),
            )

        # 腰带
        cv.create_polygon(
            cx - 28, bcy, cx + 28, bcy,
            cx + 30, bcy + 8, cx - 30, bcy + 8,
            fill=C["dress_belt"], outline="", smooth=True,
        )

        # 蝴蝶结 (背后)
        bby = bcy + 4
        cv.create_polygon(
            cx - 3, bby, cx - 22, bby - 12, cx - 18, bby,
            fill=C["ribbon"], outline=C["ribbon_dk"], width=1, smooth=True,
        )
        cv.create_polygon(
            cx - 3, bby, cx - 22, bby + 12, cx - 18, bby,
            fill=C["ribbon"], outline=C["ribbon_dk"], width=1, smooth=True,
        )
        cv.create_oval(cx - 6, bby - 4, cx + 1, bby + 4,
                        fill=C["ribbon_dk"], outline="")

        # 领口装饰
        cv.create_arc(cx - 15, bcy - 56, cx + 15, bcy - 40,
                       start=0, extent=180,
                       style="arc", outline=C["dress_lt"], width=3)

    # ── 手臂 & 道具 ─────────────────────────────────────────
    def _draw_arms(self, cx, bcy, hcy, t):
        cv = self.cv
        state = self.state
        sw = math.sin(t * 0.08)  # general swing

        # 各状态的左右手位置 (相对于肩膀偏移)
        l_hand = {"x": -35, "y": -30, "angle": 30}
        r_hand = {"x": 35, "y": -30, "angle": -30}

        if state == "wave":
            # 左手自然下垂，右手举起来挥手
            l_hand = {"x": -32, "y": -15, "angle": 15}
            wave_a = math.sin(t * 0.3) * 25
            r_hand = {"x": 30, "y": -55, "angle": -80 + wave_a}
        elif state == "dance":
            da = math.sin(t * 0.2) * 40
            l_hand = {"x": -38, "y": -55 + da, "angle": -40 + da * 0.8}
            r_hand = {"x": 38, "y": -55 - da, "angle": 40 - da * 0.8}
        elif state == "stretch":
            p = 1 - self.state_t / 55
            sp = math.sin(min(p * 2, 1) * math.pi)
            l_hand = {"x": -30 - 10 * sp, "y": -30 - 35 * sp, "angle": -40 * sp}
            r_hand = {"x": 30 + 10 * sp, "y": -30 - 35 * sp, "angle": 40 * sp}
        elif state == "read":
            l_hand = {"x": -38, "y": -10, "angle": 20}
            r_hand = {"x": 38, "y": -10, "angle": -20}
        elif state == "drink":
            dp = math.sin(self.state_t / 100 * math.pi * 4)
            l_hand = {"x": -32, "y": -15, "angle": 15}
            r_hand = {"x": 35, "y": -30 + dp * 5, "angle": -45 + dp * 10}
        elif state == "phone":
            l_hand = {"x": -32, "y": -20, "angle": 20}
            r_hand = {"x": 30, "y": -38, "angle": -55}
        elif state == "think":
            l_hand = {"x": -32, "y": -15, "angle": 15}
            r_hand = {"x": 22, "y": -48, "angle": -30}  # 手托下巴
        elif state == "bow":
            l_hand = {"x": -40, "y": -20, "angle": 35}
            r_hand = {"x": 40, "y": -20, "angle": -35}
        elif state == "clap":
            clap = abs(math.sin(t * 0.25))
            sep = 8 + (1 - clap) * 25
            l_hand = {"x": -sep, "y": -25, "angle": 10}
            r_hand = {"x": sep, "y": -25, "angle": -10}
        elif state == "pose":
            l_hand = {"x": -42, "y": -40, "angle": -60}
            r_hand = {"x": 42, "y": -20, "angle": -20}  # 叉腰
        elif state == "sleep":
            l_hand = {"x": -38, "y": 0, "angle": 40}
            r_hand = {"x": 38, "y": 0, "angle": -40}
        elif state == "happy":
            hop = math.sin(t * 0.2) * 5
            l_hand = {"x": -36, "y": -40 + hop, "angle": -20 + hop * 2}
            r_hand = {"x": 36, "y": -40 - hop, "angle": 20 - hop * 2}
        elif state == "walk":
            walk_s = math.sin(t * 0.15)
            l_hand = {"x": -30 + walk_s * 8, "y": -15, "angle": 15 + walk_s * 15}
            r_hand = {"x": 30 - walk_s * 8, "y": -15, "angle": -15 - walk_s * 15}
        elif state == "look":
            la = math.sin(self.state_t / 70 * math.pi * 2) * 12
            l_hand = {"x": -35, "y": -20 + la, "angle": 20 + la}
            r_hand = {"x": 35, "y": -20 - la, "angle": -20 - la}

        # 绘制手臂
        for hand, side in [(l_hand, -1), (r_hand, 1)]:
            sx = cx + side * 22  # 肩膀 x
            sy = bcy - 45         # 肩膀 y
            ex = cx + hand["x"]
            ey = bcy - 52 + hand["y"]

            # 上臂
            mx = (sx + ex) / 2 + side * 5
            my = (sy + ey) / 2
            cv.create_line(sx, sy, mx, my, ex, ey,
                           fill=C["skin"], width=10,
                           smooth=True, capstyle="round")
            # 袖子
            sl_x = sx + side * 2
            sl_y = sy + 2
            sl_ex = mx + side * 3
            cv.create_line(sl_x, sl_y, sl_ex, my,
                           fill=C["dress"], width=12,
                           smooth=True, capstyle="round")
            # 手掌
            cv.create_oval(ex - 6, ey - 6, ex + 6, ey + 6,
                           fill=C["skin"], outline=C["skin_sh"], width=1)

        # ── 道具 ──
        if state == "read":
            bx = cx
            by = bcy - 20
            # 书
            cv.create_rectangle(bx - 18, by - 14, bx + 18, by + 14,
                                fill="#F5E6CC", outline="#8B7355", width=2)
            cv.create_line(bx, by - 14, bx, by + 14,
                           fill="#8B7355", width=2)
            # 书页线
            for dy in (-8, -2, 4):
                cv.create_line(bx - 14, by + dy, bx - 3, by + dy,
                               fill="#C4B49A", width=1)
                cv.create_line(bx + 3, by + dy, bx + 14, by + dy,
                               fill="#C4B49A", width=1)

        elif state == "drink":
            dp = math.sin(self.state_t / 100 * math.pi * 4)
            rx = cx + r_hand["x"]
            ry = bcy - 52 + r_hand["y"] - 15
            # 杯子
            cv.create_rectangle(rx - 7, ry - 10, rx + 7, ry + 10,
                                fill="#87CEEB", outline="#5F9EA0", width=2)
            cv.create_arc(rx + 7, ry - 5, rx + 15, ry + 5,
                          start=-90, extent=180,
                          style="arc", outline="#5F9EA0", width=2)
            # 水
            cv.create_rectangle(rx - 5, ry - 5, rx + 5, ry + 8,
                                fill="#B0E0E6", outline="")
            # 喝水时气泡
            if dp < -0.5:
                cv.create_oval(rx - 2, ry - 15, rx + 2, ry - 10,
                               outline="#87CEEB", width=1)

        elif state == "phone":
            px = cx + r_hand["x"] + 5
            py = bcy - 52 + r_hand["y"] - 10
            # 手机
            cv.create_rectangle(px - 9, py - 16, px + 9, py + 16,
                                fill="#333", outline="#111", width=2)
            cv.create_rectangle(px - 7, py - 13, px + 7, py + 11,
                                fill="#4FC3F7", outline="")
            # 屏幕高光
            cv.create_rectangle(px - 5, py - 11, px + 2, py - 5,
                                fill="#81D4FA", outline="")

        elif state == "think":
            pass  # 思考气泡在 _draw_think_dots 中

        elif state == "bow":
            # 双手合十
            bx = cx
            by = bcy - 60
            cv.create_oval(bx - 8, by - 10, bx + 8, by + 10,
                           fill=C["skin"], outline=C["skin_sh"], width=1)

    # ── 腿 & 鞋子 ──────────────────────────────────────────
    def _draw_legs(self, cx, bcy, t):
        cv = self.cv
        ly = bcy + 65
        step_off = 0
        if self.state == "walk":
            step_off = math.sin(t * 0.15) * 6
        elif self.state == "dance":
            step_off = math.sin(t * 0.2) * 8

        for side, dx in [(-1, -15), (1, 15)]:
            off = step_off * side
            # 小腿
            cv.create_line(cx + dx, ly, cx + dx + off, ly + 22,
                           fill=C["skin"], width=8, capstyle="round")
            # 鞋子
            sx = cx + dx + off
            sy = ly + 22
            cv.create_oval(sx - 10, sy - 4, sx + 10, sy + 6,
                           fill=C["shoe"], outline="")

    # ── 头部 (皮肤) ────────────────────────────────────────
    def _draw_head(self, cx, hcy, t):
        cv = self.cv
        # 脖子
        cv.create_rectangle(cx - 8, hcy + 30, cx + 8, hcy + 50,
                            fill=C["skin"], outline="")
        # 头
        cv.create_oval(cx - 48, hcy - 48, cx + 48, hcy + 42,
                        fill=C["skin"], outline="")
        # 耳朵 (被头发遮挡一部分)
        for side in (-1, 1):
            ex = cx + side * 44
            cv.create_oval(ex - 6, hcy - 8, ex + 6, hcy + 8,
                           fill=C["skin"], outline=C["skin_sh"], width=1)

    # ── 脸部五官 ──────────────────────────────────────────
    def _draw_face(self, cx, hcy, t):
        cv = self.cv
        state = self.state
        ey = hcy - 2   # 眼睛中心 y
        eyes_closed = (state == "sleep"
                       or (self.blinking and self.blink_f < 6)
                       or (state == "clap" and abs(math.sin(t * 0.25)) > 0.8))

        # ── 眉毛 ──
        for dx, side in [(-14, -1), (14, 1)]:
            ex = cx + dx
            by = ey - 18
            if state == "think" or state == "look":
                tilt = side * 3
            elif state == "sleep":
                tilt = side * 4
            elif state == "bow":
                tilt = side * 2
            else:
                tilt = 0
            cv.create_line(ex - 9 * side, by - tilt,
                           ex + 3 * side, by + tilt * 0.3,
                           fill=C["eyebrow"], width=2, capstyle="round")

        # ── 眼睛 ──
        for dx in (-14, 14):
            ex = cx + dx

            if eyes_closed:
                # 闭眼 - 优雅弧线
                cv.create_arc(ex - 9, ey - 5, ex + 9, ey + 5,
                              start=0, extent=180,
                              style="arc", outline=C["eye_lash"], width=2)
                # 睫毛
                cv.create_line(ex - 9, ey, ex - 12, ey - 3,
                               fill=C["eye_lash"], width=1.5)
                cv.create_line(ex + 9, ey, ex + 12, ey - 3,
                               fill=C["eye_lash"], width=1.5)

            elif state == "happy":
                # 开心弯眼
                cv.create_arc(ex - 9, ey - 3, ex + 9, ey + 9,
                              start=20, extent=140,
                              style="arc", outline=C["eye_lash"],
                              width=2.5)
            elif state == "dance":
                # 闪亮大眼
                self._draw_big_eye(ex, ey, sparkle=True, t=t)
            else:
                # 普通大眼 ( anime 风格)
                self._draw_big_eye(ex, ey, sparkle=(state == "pose"), t=t)

        # ── 鼻子 ──
        ny = hcy + 12
        cv.create_line(cx, ny - 3, cx - 3, ny + 2, cx, ny + 1,
                       fill=C["nose"], width=1.5, smooth=True)

        # ── 嘴巴 ──
        my = ny + 5
        if state == "happy" or state == "dance":
            cv.create_arc(cx - 8, my - 3, cx + 8, my + 8,
                          start=200, extent=140,
                          style="arc", outline=C["lip"], width=2)
            # 微笑露齿
            cv.create_arc(cx - 5, my, cx + 5, my + 5,
                          start=200, extent=140,
                          fill=C["white"], outline="", style="pieslice")
        elif state == "sleep":
            cv.create_oval(cx - 3, my, cx + 3, my + 4,
                           fill=C["lip_lt"], outline="")
        elif state == "stretch":
            cv.create_oval(cx - 5, my - 2, cx + 5, my + 8,
                           fill=C["lip"], outline=C["lip_lt"], width=1)
        elif state == "drink":
            cv.create_oval(cx - 4, my - 1, cx + 4, my + 6,
                           fill=C["lip"], outline="")
        elif state == "bow":
            cv.create_arc(cx - 6, my - 2, cx + 6, my + 5,
                          start=200, extent=140,
                          style="arc", outline=C["lip"], width=1.5)
        elif state == "think":
            # 小嘴嘟嘴
            cv.create_oval(cx - 4, my, cx + 4, my + 6,
                           fill=C["lip"], outline="")
        else:
            # 微笑
            cv.create_arc(cx - 6, my - 2, cx + 6, my + 5,
                          start=200, extent=140,
                          style="arc", outline=C["lip"], width=1.5)

        # ── 腮红 ──
        for dx in (-28, 28):
            cv.create_oval(cx + dx - 8, hcy + 10,
                           cx + dx + 8, hcy + 20,
                           fill=C["blush"], outline="", stipple="gray50")

    def _draw_big_eye(self, ex, ey, sparkle=False, t=0):
        """绘制 anime 风格大眼睛"""
        cv = self.cv

        # 眼白 (大杏仁形)
        cv.create_oval(ex - 12, ey - 14, ex + 12, ey + 10,
                       fill=C["eye_w"], outline=C["eye_lash"], width=2)

        # 虹膜
        look_x = min(max((self.mx - ex) * 0.04, -3), 3)
        look_y = min(max((self.my - ey) * 0.04, -2), 2)
        ix, iy = ex + look_x, ey + look_y

        # 虹膜渐变 (用多层实现)
        cv.create_oval(ix - 8, iy - 9, ix + 8, iy + 7,
                       fill="#5D4037", outline="")
        cv.create_oval(ix - 6, iy - 7, ix + 6, iy + 5,
                       fill=C["eye_iris"], outline="")
        # 虹膜上半深色
        cv.create_arc(ix - 6, iy - 7, ix + 6, iy + 5,
                      start=0, extent=180,
                      fill="#2C1810", outline="")

        # 瞳孔
        cv.create_oval(ix - 3, iy - 3, ix + 3, iy + 5,
                       fill="#111", outline="")

        # 高光
        cv.create_oval(ix - 5, iy - 6, ix - 1, iy - 2,
                       fill=C["eye_hi"], outline="")
        cv.create_oval(ix + 2, iy + 1, ix + 4, iy + 3,
                       fill=C["eye_hi"], outline="")
        if sparkle:
            # 额外星光
            for angle_off in range(0, 360, 90):
                a = math.radians(angle_off + t * 3)
                sx = ix + 10 * math.cos(a)
                sy = iy - 2 + 10 * math.sin(a)
                cv.create_oval(sx - 1, sy - 1, sx + 1, sy + 1,
                               fill="white", outline="")

        # 上眼线 (加粗)
        cv.create_arc(ex - 12, ey - 14, ex + 12, ey + 10,
                      start=30, extent=120,
                      style="arc", outline=C["eye_lash"], width=3)

        # 睫毛
        cv.create_line(ex - 12, ey - 4, ex - 15, ey - 9,
                       fill=C["eye_lash"], width=2)
        cv.create_line(ex + 12, ey - 4, ex + 15, ey - 9,
                       fill=C["eye_lash"], width=2)

    # ── 前发层 (刘海 + 侧发) ──────────────────────────────
    def _draw_hair_front(self, cx, hcy, t):
        cv = self.cv
        sway = math.sin(t * 0.035) * 2

        # ── 刘海 (空气刘海，有层次) ──
        bangs = [
            (-35, -42, -28, -10),   # 左 1
            (-24, -46, -18, -8),    # 左 2
            (-14, -48, -10, -6),    # 中左
            (-2,  -48, 2,   -6),    # 中
            (10,  -48, 14,  -6),    # 中右
            (20,  -46, 24,  -8),    # 右 2
            (30,  -42, 35,  -10),   # 右 1
        ]
        for x1, y1, x2, y2 in bangs:
            # 每缕刘海有微妙弧度
            mid_x = (x1 + x2) / 2 + sway * 0.5
            mid_y = (y1 + y2) / 2 - 5
            cv.create_polygon(
                cx + x1 - 5, hcy + y1,
                cx + mid_x, hcy + mid_y,
                cx + x2 + 5, hcy + y2,
                cx + x2 + 2, hcy + y2 + 6,
                cx + x1 - 2, hcy + y2 + 6,
                fill=C["hair"], outline="", smooth=True,
            )
            # 刘海高光
            cv.create_line(
                cx + x1 + 2, hcy + y1 + 5,
                cx + (x1 + x2) / 2 + 2, hcy + mid_y + 3,
                fill=C["hair_hi"], width=1.5,
            )

        # ── 侧发 (两侧垂落) ──
        for side in (-1, 1):
            sx = cx + side * 44
            cv.create_polygon(
                sx, hcy - 20,
                sx + side * 8 + sway * side * 0.3, hcy + 10,
                sx + side * 5 + sway * side * 0.5, hcy + 50,
                sx + side * 2 + sway * side * 0.7, hcy + 80,
                sx - side * 3 + sway * side * 0.6, hcy + 75,
                sx - side * 2, hcy + 30,
                fill=C["hair"], outline="", smooth=True,
            )
            # 侧发高光
            cv.create_line(
                sx + side * 2, hcy - 10,
                sx + side * 5 + sway * side * 0.3, hcy + 35,
                fill=C["hair_hi"], width=1.5,
            )

        # ── 头顶发弧 ──
        cv.create_arc(cx - 48, hcy - 56, cx + 48, hcy - 8,
                       start=20, extent=140,
                       fill=C["hair"], outline="", style="pieslice")
        # 顶部高光
        cv.create_arc(cx - 35, hcy - 52, cx + 35, hcy - 18,
                       start=30, extent=120,
                       style="arc", outline=C["hair_hi"], width=2)

    # ── 发饰 ──────────────────────────────────────────────
    def _draw_hair_accessory(self, cx, hcy, t):
        cv = self.cv
        sway = math.sin(t * 0.03) * 2

        # 右侧发簪 / 蝴蝶结发夹
        ax = cx + 38 + sway * 0.3
        ay = hcy - 35

        # 发夹
        cv.create_line(ax - 15, ay + 2, ax + 15, ay - 3,
                       fill=C["gold"], width=2)
        # 花朵
        for i in range(5):
            a = math.radians(i * 72 + t * 0.5)
            px = ax + 6 * math.cos(a)
            py = ay + 6 * math.sin(a)
            cv.create_oval(px - 4, py - 4, px + 4, py + 4,
                           fill="#FFB6C1", outline="#FF69B4", width=1)
        # 花心
        cv.create_oval(ax - 3, ay - 3, ax + 3, ay + 3,
                       fill=C["gold"], outline="")

    # ── Zzz ───────────────────────────────────────────────
    def _draw_zzz(self, x, y, t):
        off = math.sin(t * 0.04) * 5
        for i, (dx, dy, fs) in enumerate(
                [(0, 0, 11), (15, -15, 14), (30, -32, 17)]):
            self.cv.create_text(
                x + dx + off * (i + 1) / 3, y + dy,
                text="Z", font=("Arial", fs, "bold"), fill="#6495ED",
            )

    # ── 思考气泡 ──────────────────────────────────────────
    def _draw_think_dots(self, x, y, t):
        phase = (t * 0.1) % 3
        for i in range(3):
            size = 3 + ((phase + i) % 3) * 2
            alpha = max(0, 1 - abs(((phase + i) % 3) - 1.5) / 1.5)
            gray = int(180 - alpha * 80)
            color = f"#{gray:02x}{gray:02x}{gray:02x}"
            self.cv.create_oval(x + i * 12, y - i * 8 - size,
                                x + i * 12 + size, y - i * 8,
                                fill=color, outline="")

    # ── 气泡 ─────────────────────────────────────────────
    def _draw_bubble(self):
        cv = self.cv
        txt = self.bubble_txt
        lines = txt.split("\n")
        max_c = max(len(l) for l in lines)
        # 中文字符宽度约 13px
        bw = min(250, max(max_c * 13 + 28, 110))
        bh = len(lines) * 22 + 24
        bx, by = WIN_W // 2, 48

        x1, y1 = bx - bw // 2, by - bh // 2
        x2, y2 = bx + bw // 2, by + bh // 2

        # 阴影
        cv.create_rectangle(x1 + 3, y1 + 3, x2 + 3, y2 + 3,
                            fill="#AAAAAA", outline="", stipple="gray50")
        # 圆角气泡
        cv.create_rectangle(x1, y1, x2, y2,
                            fill="white", outline="#FFB6C1", width=2)
        # 指示小三角
        cv.create_polygon(bx - 6, y2, bx + 6, y2, bx, y2 + 10,
                          fill="white", outline="#FFB6C1")
        cv.create_line(bx - 5, y2, bx + 5, y2,
                       fill="white", width=2)
        # 文字
        cv.create_text(bx + 1, by + 1, text=txt,
                       font=("Microsoft YaHei", 9),
                       fill="#333", justify="center")

    # ═══════════════════════════════════════════════════════════
    #  主循环
    # ═══════════════════════════════════════════════════════════
    def _loop(self):
        self.tick += 1
        self._update_state()
        self._update_particles()

        if self.bubble_t > 0:
            self.bubble_t -= 1
            if self.bubble_t <= 0:
                self.bubble_txt = ""

        self._draw()
        self.root.after(1000 // FPS, self._loop)

    def run(self):
        self.root.mainloop()


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    DesktopPet().run()
