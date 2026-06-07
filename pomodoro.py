"""
🍅 番茄钟 - Pomodoro Timer
Python + Tkinter 桌面版
"""
import tkinter as tk
from tkinter import ttk, Canvas
import math
import time
import json
import os
import sys
import winsound
import threading
from pathlib import Path

# ──────────── Constants ────────────
APP_NAME = "🍅 番茄钟"
DATA_FILE = os.path.join(os.path.expanduser("~"), ".pomodoro_data.json")
DEFAULT_CONFIG = {
    "work": 25,       # minutes
    "short": 5,       # minutes
    "long": 15,       # minutes
    "long_interval": 4,  # work sessions before a long break
}

# Color scheme
COLORS = {
    "work":       {"main": "#ff6b6b", "light": "#ff8e8e", "dim": "#5a3035"},
    "short":      {"main": "#4ecdc4", "light": "#6ee7de", "dim": "#2a4548"},
    "long":       {"main": "#5b7fff", "light": "#7d9aff", "dim": "#2a3560"},
    "bg":         "#1e1e2e",
    "card":       "#282840",
    "surface":    "#303050",
    "text":       "#e0e0f0",
    "subtext":    "#9090b0",
    "white":      "#ffffff",
}


# ──────────── Data Persistence ────────────
def load_data():
    data = {
        "config": dict(DEFAULT_CONFIG),
        "total_completed": 0,
        "today_count": 0,
        "date": "",
    }
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            data["config"].update(saved.get("config", {}))
            data["total_completed"] = saved.get("total_completed", 0)
            today = time.strftime("%Y-%m-%d")
            if saved.get("date") == today:
                data["today_count"] = saved.get("today_count", 0)
            data["date"] = today
    except Exception:
        pass
    return data


def save_data(config, total_completed, today_count):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "config": config,
                "total_completed": total_completed,
                "today_count": today_count,
                "date": time.strftime("%Y-%m-%d"),
            }, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ──────────── Notification ────────────
def show_notification(title, message):
    """Show Windows 10 toast notification."""
    try:
        from win10toast import ToastNotifier
        ToastNotifier().show_toast(title, message, duration=5, threaded=True)
    except Exception:
        pass


# ──────────── Main Application ────────────
class PomodoroApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.configure(bg=COLORS["bg"])

        # Window size & center
        self.W = 420
        self.H = 580
        self.root.geometry(f"{self.W}x{self.H}")
        self.root.minsize(380, 520)
        self.root.resizable(True, True)
        self._center_window()

        # State
        data = load_data()
        self.config = data["config"]
        self.total_completed = data["total_completed"]
        self.today_count = data["today_count"]
        self.mode = "work"          # work | short | long
        self.total_sec = self.config["work"] * 60
        self.time_left = self.total_sec
        self.running = False
        self.timer_id = None
        self.sessions_done = 0      # work sessions done in current cycle
        self.settings_visible = False

        # ── Build UI ──
        self._build_fonts()
        self._build_tabs()
        self._build_ring()
        self._build_controls()
        self._build_session_dots()
        self._build_stats()
        self._build_settings()

        # ── Init display ──
        self._switch_mode("work")
        self._update_display()
        self._update_dots()

        # ── Bindings ──
        self.root.bind("<space>", lambda e: self.toggle())
        self.root.bind("<Key-r>", lambda e: self.reset())
        self.root.bind("<Key-s>", lambda e: self.skip())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ──────── Helpers ────────
    def _center_window(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - self.W) // 2
        y = (sh - self.H) // 2
        self.root.geometry(f"+{x}+{y}")

    def _build_fonts(self):
        # Detect available fonts
        self.font_timer = ("Consolas", 52, "bold")
        self.font_label = ("Microsoft YaHei UI", 11)
        self.font_tab = ("Microsoft YaHei UI", 11, "bold")
        self.font_btn = ("Segoe UI Symbol", 16)
        self.font_stat = ("Microsoft YaHei UI", 10)

    # ──────── Tabs ────────
    def _build_tabs(self):
        self.tab_frame = tk.Frame(self.root, bg=COLORS["surface"])
        self.tab_frame.place(relx=0.5, y=20, anchor="n", width=350, height=44)
        # make it look like a rounded pill (via inner frames)
        self.tab_inner = tk.Frame(self.tab_frame, bg=COLORS["surface"])
        self.tab_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.tabs = {}
        for key, label in [("work", "🍅 专注"), ("short", "☕ 短休息"), ("long", "🌿 长休息")]:
            btn = tk.Button(
                self.tab_inner, text=label,
                font=self.font_tab, relief="flat", borderwidth=0,
                bg=COLORS["surface"], fg=COLORS["subtext"],
                activebackground=COLORS["card"], activeforeground=COLORS["text"],
                cursor="hand2",
                command=lambda k=key: self._switch_mode(k),
            )
            btn.pack(side="left", fill="both", expand=True, padx=1, pady=1)
            self.tabs[key] = btn

    # ──────── Ring Canvas ────────
    def _build_ring(self):
        self.canvas_size = 260
        self.ring_radius = 110
        self.ring_width = 12
        self.cx = self.canvas_size / 2
        self.cy = self.canvas_size / 2

        self.canvas = Canvas(
            self.root, width=self.canvas_size, height=self.canvas_size,
            bg=COLORS["bg"], highlightthickness=0,
        )
        self.canvas.place(relx=0.5, y=100, anchor="n")

        # Background ring
        self.ring_bg_id = self.canvas.create_arc(
            self.cx - self.ring_radius, self.cy - self.ring_radius,
            self.cx + self.ring_radius, self.cy + self.ring_radius,
            start=90, extent=360,
            style="arc", outline=COLORS["surface"], width=self.ring_width,
        )

        # Foreground ring (progress)
        self.ring_fg_id = self.canvas.create_arc(
            self.cx - self.ring_radius, self.cy - self.ring_radius,
            self.cx + self.ring_radius, self.cy + self.ring_radius,
            start=90, extent=0,  # starts empty
            style="arc", outline=COLORS["work"]["main"],
            width=self.ring_width,
        )

        # Time text (centered on canvas)
        self.time_text = self.canvas.create_text(
            self.cx, self.cy - 10,
            text="25:00", font=self.font_timer,
            fill=COLORS["text"], anchor="center",
        )

        # Status label below time
        self.status_text = self.canvas.create_text(
            self.cx, self.cy + 32,
            text="准备开始", font=self.font_label,
            fill=COLORS["subtext"], anchor="center",
        )

    # ──────── Controls ────────
    def _build_controls(self):
        ctrl_y = 400
        self.ctrl_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.ctrl_frame.place(relx=0.5, y=ctrl_y, anchor="center")

        btn_bg = COLORS["surface"]
        btn_fg = COLORS["text"]
        btn_active_bg = COLORS["card"]

        def make_btn(text, cmd, size=48, font_size=18):
            return tk.Button(
                self.ctrl_frame, text=text, command=cmd,
                font=("Segoe UI Symbol", font_size), relief="flat", borderwidth=0,
                bg=btn_bg, fg=btn_fg,
                activebackground=btn_active_bg, activeforeground=COLORS["white"],
                cursor="hand2",
                width=2, height=1,
            )

        self.btn_reset = make_btn("⟳", self.reset)
        self.btn_reset.pack(side="left", padx=8)

        self.btn_play = tk.Button(
            self.ctrl_frame, text="▶", command=self.toggle,
            font=("Segoe UI Symbol", 22), relief="flat", borderwidth=0,
            bg=COLORS["work"]["main"], fg=COLORS["white"],
            activebackground=COLORS["work"]["light"], activeforeground=COLORS["white"],
            cursor="hand2",
            width=3, height=1,
        )
        self.btn_play.pack(side="left", padx=8)

        self.btn_skip = make_btn("⏭", self.skip)
        self.btn_skip.pack(side="left", padx=8)

    # ──────── Session Dots ────────
    def _build_session_dots(self):
        self.dots_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.dots_frame.place(relx=0.5, y=454, anchor="center")
        self.dot_canvases = []
        for i in range(self.config["long_interval"]):
            c = Canvas(
                self.dots_frame, width=16, height=16,
                bg=COLORS["bg"], highlightthickness=0,
            )
            c.pack(side="left", padx=5)
            c.create_oval(2, 2, 14, 14, fill=COLORS["surface"], outline="")
            self.dot_canvases.append(c)

    def _update_dots(self):
        total = self.config["long_interval"]
        for i, c in enumerate(self.dot_canvases):
            c.delete("all")
            if i < self.sessions_done:
                color = COLORS["work"]["main"]
                c.create_oval(1, 1, 15, 15, fill=color, outline="")
            else:
                c.create_oval(3, 3, 13, 13, fill=COLORS["surface"], outline="")

    # ──────── Stats ────────
    def _build_stats(self):
        self.stats_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.stats_frame.place(relx=0.5, y=490, anchor="center")

        self.stat_total_label = tk.Label(
            self.stats_frame, text="🍅 完成 0",
            font=self.font_stat, bg=COLORS["bg"], fg=COLORS["subtext"],
        )
        self.stat_total_label.pack(side="left", padx=20)

        self.stat_today_label = tk.Label(
            self.stats_frame, text="📅 今日 0",
            font=self.font_stat, bg=COLORS["bg"], fg=COLORS["subtext"],
        )
        self.stat_today_label.pack(side="left", padx=20)

    def _update_stats(self):
        self.stat_total_label.config(text=f"🍅 完成 {self.total_completed}")
        self.stat_today_label.config(text=f"📅 今日 {self.today_count}")

    # ──────── Settings ────────
    def _build_settings(self):
        # Toggle button
        self.settings_btn = tk.Button(
            self.root, text="⚙ 设置", command=self._toggle_settings,
            font=self.font_label, relief="flat", borderwidth=0,
            bg=COLORS["bg"], fg=COLORS["subtext"],
            activebackground=COLORS["bg"], activeforeground=COLORS["text"],
            cursor="hand2",
        )
        self.settings_btn.place(relx=0.5, y=530, anchor="center")

        # Settings panel (hidden by default)
        self.settings_frame = tk.Frame(self.root, bg=COLORS["card"])
        self.settings_vars = {}
        labels = [
            ("专注时长 (分钟)", "work"),
            ("短休息 (分钟)", "short"),
            ("长休息 (分钟)", "long"),
            ("长休息间隔 (次)", "long_interval"),
        ]
        for i, (label, key) in enumerate(labels):
            row = tk.Frame(self.settings_frame, bg=COLORS["card"])
            row.pack(fill="x", padx=16, pady=5)
            tk.Label(
                row, text=label, font=self.font_stat,
                bg=COLORS["card"], fg=COLORS["subtext"],
            ).pack(side="left")
            var = tk.StringVar(value=str(self.config[key]))
            self.settings_vars[key] = var
            entry = tk.Entry(
                row, textvariable=var, font=self.font_stat,
                bg=COLORS["surface"], fg=COLORS["text"],
                insertbackground=COLORS["text"],
                relief="flat", borderwidth=0,
                width=6, justify="center",
            )
            entry.pack(side="right", ipady=3)

        # Save button row
        save_row = tk.Frame(self.settings_frame, bg=COLORS["card"])
        save_row.pack(fill="x", padx=16, pady=(10, 8))
        tk.Button(
            save_row, text="保存", command=self._save_settings,
            font=self.font_stat, relief="flat", borderwidth=0,
            bg=COLORS["work"]["main"], fg=COLORS["white"],
            activebackground=COLORS["work"]["light"], activeforeground=COLORS["white"],
            cursor="hand2", padx=20, pady=4,
        ).pack(side="right")

    def _toggle_settings(self):
        if self.settings_visible:
            self.settings_frame.place_forget()
            self.settings_visible = False
            self.H = 580
        else:
            # Refresh entry values
            for key, var in self.settings_vars.items():
                var.set(str(self.config[key]))
            self.settings_frame.place(relx=0.5, y=555, anchor="n", width=350, height=160)
            self.settings_visible = True
            self.H = 750
        self.root.geometry(f"{self.W}x{self.H}")

    def _save_settings(self):
        try:
            self.config["work"] = max(1, min(120, int(self.settings_vars["work"].get())))
            self.config["short"] = max(1, min(60, int(self.settings_vars["short"].get())))
            self.config["long"] = max(1, min(60, int(self.settings_vars["long"].get())))
            self.config["long_interval"] = max(1, min(10, int(self.settings_vars["long_interval"].get())))
        except ValueError:
            pass  # ignore invalid input, keep old values

        # Update entry fields
        for key, var in self.settings_vars.items():
            var.set(str(self.config[key]))

        # Rebuild dots if interval changed
        self._rebuild_dots()

        # If mode matches a changed setting, update timer
        if self.mode == "work":
            self.total_sec = self.config["work"] * 60
        elif self.mode == "short":
            self.total_sec = self.config["short"] * 60
        elif self.mode == "long":
            self.total_sec = self.config["long"] * 60

        if not self.running:
            self.time_left = self.total_sec
            self._update_display()

        self._persist()
        self._toggle_settings()  # close panel

        # Flash feedback
        self.settings_btn.config(fg=COLORS["work"]["main"])
        self.root.after(600, lambda: self.settings_btn.config(fg=COLORS["subtext"]))

    def _rebuild_dots(self):
        for c in self.dot_canvases:
            c.destroy()
        self.dot_canvases.clear()
        for i in range(self.config["long_interval"]):
            c = Canvas(self.dots_frame, width=16, height=16,
                       bg=COLORS["bg"], highlightthickness=0)
            c.pack(side="left", padx=5)
            c.create_oval(2, 2, 14, 14, fill=COLORS["surface"], outline="")
            self.dot_canvases.append(c)
        self._update_dots()

    # ──────── Mode Switching ────────
    def _switch_mode(self, mode):
        self.mode = mode
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

        if mode == "work":
            self.total_sec = self.config["work"] * 60
        elif mode == "short":
            self.total_sec = self.config["short"] * 60
        else:
            self.total_sec = self.config["long"] * 60

        self.time_left = self.total_sec

        # Update tab styles
        for key, btn in self.tabs.items():
            if key == mode:
                btn.config(bg=COLORS["card"], fg=COLORS[key]["main"],
                           activebackground=COLORS["card"], activeforeground=COLORS[key]["main"])
            else:
                btn.config(bg=COLORS["surface"], fg=COLORS["subtext"],
                           activebackground=COLORS["card"], activeforeground=COLORS["text"])

        # Update play button color
        self.btn_play.config(
            bg=COLORS[mode]["main"],
            activebackground=COLORS[mode]["light"],
        )

        # Update status
        status_map = {"work": "准备专注", "short": "短暂休息", "long": "深度放松"}
        self.canvas.itemconfig(self.status_text, text=status_map[mode])

        # Reset ring
        self._update_display()
        self.btn_play.config(text="▶")

    # ──────── Timer ────────
    def _update_display(self):
        m, s = divmod(self.time_left, 60)
        text = f"{m:02d}:{s:02d}"
        self.canvas.itemconfig(self.time_text, text=text)

        # Ring progress
        fraction = self.time_left / self.total_sec if self.total_sec > 0 else 0
        extent = -(fraction * 359.999)  # negative for counter-clockwise from 90°
        self.canvas.itemconfig(self.ring_fg_id, start=90, extent=extent)

        # Window title
        status_cn = {"work": "专注", "short": "短休息", "long": "长休息"}
        self.root.title(f"{text} - {status_cn.get(self.mode, '')} - 番茄钟")

    def _tick(self):
        if not self.running:
            return
        self.time_left -= 1
        self._update_display()

        if self.time_left <= 0:
            self._finish()
        else:
            self.timer_id = self.root.after(1000, self._tick)

    def toggle(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.running = True
        self.btn_play.config(text="⏸")
        status_map = {"work": "专注中...", "short": "休息中...", "long": "深度放松..."}
        self.canvas.itemconfig(self.status_text, text=status_map[self.mode])
        self.timer_id = self.root.after(1000, self._tick)

    def _pause(self):
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.btn_play.config(text="▶")
        self.canvas.itemconfig(self.status_text, text="已暂停")

    def reset(self):
        self._pause()
        self.time_left = self.total_sec
        self._update_display()
        status_map = {"work": "准备专注", "short": "短暂休息", "long": "深度放松"}
        self.canvas.itemconfig(self.status_text, text=status_map[self.mode])

    def skip(self):
        self._pause()
        self._finish()

    def _finish(self):
        self._pause()
        # Play sound in background thread
        threading.Thread(target=self._play_sound, daemon=True).start()

        if self.mode == "work":
            self.sessions_done += 1
            self.total_completed += 1
            self.today_count += 1
            self._persist()

            if self.sessions_done >= self.config["long_interval"]:
                self.sessions_done = 0
                show_notification("🍅 专注完成！", "已完成一组番茄钟，来次长休息吧~")
                self.root.after(300, lambda: self._switch_mode("long"))
            else:
                show_notification("🍅 专注完成！", "休息一下吧，你做得很好~")
                self.root.after(300, lambda: self._switch_mode("short"))
        else:
            show_notification("⏰ 时间到！", "休息结束，继续加油！")
            self.root.after(300, lambda: self._switch_mode("work"))

        self._update_dots()
        self._update_stats()

    def _play_sound(self):
        """Play a pleasant chime using winsound.Beep."""
        try:
            notes = [523, 659, 784, 1047]  # C5 E5 G5 C6
            durations = [200, 200, 200, 400]
            for freq, dur in zip(notes, durations):
                winsound.Beep(freq, dur)
        except Exception:
            pass

    # ──────── Persistence ────────
    def _persist(self):
        save_data(self.config, self.total_completed, self.today_count)

    # ──────── Lifecycle ────────
    def _on_close(self):
        self._pause()
        self._persist()
        self.root.destroy()


# ──────────── Entry Point ────────────
def main():
    root = tk.Tk()
    # Try to set a reasonable default icon (won't crash if missing)
    try:
        if sys.platform == "win32":
            root.iconbitmap(default="tomato.ico")
    except Exception:
        pass
    app = PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
