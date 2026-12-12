import json
import math
import os
import re
import shutil
import sys
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageEnhance, ImageFilter
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False


# User-recorded events are stored separately from the built-in research library.
# Linux follows the XDG data-directory convention. Existing Windows builds keep
# their original Documents location when this file is run there.
if sys.platform.startswith("linux"):
    DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    DATA = DATA_HOME / "twisted-forecaster" / "TwistedForecaster_events.json"
else:
    DATA = Path.home() / "Documents" / "TwistedForecaster_events.json"

UI_FONT = "DejaVu Sans" if sys.platform.startswith("linux") else "Segoe UI"

BG = "#0b1422"
PANEL = "#142238"
PANEL2 = "#1d304a"
PANEL3 = "#263b58"
BORDER = "#2c4260"
WHITE = "#eaf2ff"
MUTED = "#9aafc8"
GREEN = "#4ade80"
ORANGE = "#fb923c"
RED = "#fb7185"
YELLOW = "#fbbf24"
BLUE = "#60a5fa"
CYAN = "#2dd4bf"
PURPLE = "#a78bfa"

OCR_PATTERNS = {
    "temp": r"TEMPERATURE\s*\.{0,30}\s*(-?\d+(?:\.\d+)?)",
    "dew": r"DEWPOINT\s*\.{0,30}\s*(-?\d+(?:\.\d+)?)",
    "cape": r"(?<!3)CAPE\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "cape3": r"3CAPE\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "lapse03": r"0\s*[-–]\s*3KM\s*LAPSE\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "lapse36": r"3\s*[-–]\s*6KM\s*LAPSE\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "pwat": r"PWAT\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "srh": r"SRH\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "rh700": r"700\s*[-–]\s*500MB\s*RH\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "surfrh": r"SURFACE\s*RH\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "stp": r"STP\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
    "vtp": r"VTP\s*\.{0,30}\s*(\d+(?:\.\d+)?)",
}



class RoundedButton(tk.Canvas):
    """A small, rounded, colour-coded button drawn on a Tk canvas."""

    COLOURS = {
        "Forecast": ("#2563eb", "#3b82f6", "#1d4ed8"),
        "Event History": ("#6d42c4", "#805ad5", "#5b35aa"),
        "Image Reader": ("#c26a1b", "#e18a32", "#a95512"),
        "About": ("#3b526e", "#4c6685", "#30445e"),
        "Generate estimate": ("#2563eb", "#3b82f6", "#1d4ed8"),
        "Clear readings": ("#40536b", "#536b87", "#30445e"),
        "Save as observed event": ("#16834b", "#22a45e", "#11663a"),
        "Export History": ("#0f8290", "#12a4b4", "#0b6874"),
        "Import History": ("#2563eb", "#3b82f6", "#1d4ed8"),
        "Add to History": ("#16834b", "#22a45e", "#11663a"),
        "Reset History": ("#b83250", "#dc4665", "#982642"),
        "Delete Selected": ("#9f3046", "#c43d58", "#84283d"),
        "Cancel": ("#40536b", "#536b87", "#30445e"),
        "Save event": ("#16834b", "#22a45e", "#11663a"),
        "Choose screenshot": ("#2563eb", "#3b82f6", "#1d4ed8"),
        "Read screenshot": ("#6d42c4", "#805ad5", "#5b35aa"),
        "Import recognised values": ("#16834b", "#22a45e", "#11663a"),
    }

    def __init__(self, master, text, command=None, **kwargs):
        self.text = text
        self.command = command
        self.normal, self.hover, self.pressed = self.COLOURS.get(
            text, ("#2563eb", "#3b82f6", "#1d4ed8")
        )
        self.active = False
        self.is_hovered = False
        self.is_pressed = False
        self.font = tkfont.Font(family=UI_FONT, size=10, weight="bold")
        requested_width = max(96, self.font.measure(text) + 34)
        # Match the parent surface so the canvas has no dark rectangular halo.
        try:
            parent_bg = master.cget("background")
            if not parent_bg:
                raise tk.TclError
        except (tk.TclError, TypeError):
            try:
                parent_bg = ttk.Style(master).lookup(master.cget("style") or "TFrame", "background") or BG
            except tk.TclError:
                parent_bg = BG
        super().__init__(
            master,
            width=requested_width,
            height=42,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            relief="flat",
            cursor="hand2",
            takefocus=True,
        )
        self.bind("<Configure>", self._draw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Return>", self._invoke)
        self.bind("<space>", self._invoke)
        self._draw()

    @staticmethod
    def _rounded_points(x1, y1, x2, y2, radius):
        points = []
        corners = [
            (x2 - radius, y1 + radius, -90),
            (x2 - radius, y2 - radius, 0),
            (x1 + radius, y2 - radius, 90),
            (x1 + radius, y1 + radius, 180),
        ]
        for cx, cy, start in corners:
            for step in range(7):
                angle = (start + step * 15) * 3.141592653589793 / 180
                points.extend((cx + radius * math.cos(angle),
                               cy + radius * math.sin(angle)))
        return points

    def _draw(self, _event=None):
        self.delete("all")
        width = max(self.winfo_width(), int(float(self.cget("width"))))
        height = max(self.winfo_height(), int(float(self.cget("height"))))
        colour = self.pressed if self.is_pressed else self.hover if self.is_hovered else self.normal
        if self.active and not self.is_hovered and not self.is_pressed:
            colour = self.hover
        inset = 1.5
        points = self._rounded_points(inset, inset, width - inset, height - inset, 12)
        self.create_polygon(
            points,
            smooth=False,
            fill=colour,
            outline=colour,
            width=1,
        )
        self.create_text(
            width / 2,
            height / 2,
            text=self.text,
            fill="#ffffff",
            font=self.font,
        )

    def _on_enter(self, _event=None):
        self.is_hovered = True
        self._draw()

    def _on_leave(self, _event=None):
        self.is_hovered = False
        self.is_pressed = False
        self._draw()

    def _on_press(self, _event=None):
        self.is_pressed = True
        self.focus_set()
        self._draw()

    def _on_release(self, event=None):
        was_pressed = self.is_pressed
        self.is_pressed = False
        self._draw()
        if was_pressed and event and 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self._run_command()

    def _invoke(self, _event=None):
        self._run_command()

    def _run_command(self):
        if callable(self.command):
            self.command()

    def set_active(self, active):
        self.active = bool(active)
        self._draw()


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Twisted Forecaster")
        self.geometry("1280x860")
        self.minsize(1000, 720)
        self.configure(bg=BG)

        self.events = self.load()
        self.last = None
        self.vars = {}
        self.hodo = tk.StringVar(value="Unknown")
        self.image_path = None
        self.recognised = {}

        self.configure_styles()
        self.build_shell()
        self.page("Forecast")

    # ---------------- STYLE / SHELL ----------------

    def configure_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=(UI_FONT, 10))
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=WHITE, font=(UI_FONT, 10))
        style.configure("Title.TLabel", font=(UI_FONT, 22, "bold"), foreground=WHITE)
        style.configure("Sub.TLabel", foreground=MUTED, font=(UI_FONT, 10))
        style.configure("TSeparator", background=BORDER)
        style.configure(
            "TCombobox",
            fieldbackground=PANEL2,
            background=PANEL2,
            foreground=WHITE,
            arrowcolor=CYAN,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=(9, 7),
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", PANEL2), ("focus", PANEL2)],
            foreground=[("readonly", WHITE)],
            selectbackground=[("readonly", PANEL2)],
            selectforeground=[("readonly", WHITE)],
        )
        style.configure(
            "Treeview",
            rowheight=34,
            background=PANEL,
            fieldbackground=PANEL,
            foreground=WHITE,
            borderwidth=0,
            font=(UI_FONT, 10),
            relief="flat",
        )
        style.configure(
            "Treeview.Heading",
            background=PANEL3,
            foreground=WHITE,
            font=(UI_FONT, 9, "bold"),
            padding=(10, 9),
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", "#315c91")],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "TScrollbar",
            background=PANEL2,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=MUTED,
        )

    def build_shell(self):
        header = tk.Frame(self, bg=PANEL, padx=20, pady=11, highlightthickness=1, highlightbackground=BORDER)
        header.pack(fill="x", padx=12, pady=(12, 10))

        brand = tk.Frame(header, bg=PANEL)
        brand.pack(side="left", fill="y")
        tk.Label(
            brand,
            text="TWISTED FORECASTER",
            bg=PANEL,
            fg=WHITE,
            font=(UI_FONT, 21, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand,
            text="IN-GAME ENVIRONMENT & EVENT ANALYSIS",
            bg=PANEL,
            fg=CYAN,
            font=(UI_FONT, 8, "bold"),
        ).pack(anchor="w", pady=(1, 0))

        tk.Label(
            header,
            text="UNOFFICIAL COMMUNITY TOOL",
            bg=PANEL2,
            fg=MUTED,
            font=(UI_FONT, 8, "bold"),
            padx=12,
            pady=7,
        ).pack(side="right", anchor="center")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        nav = tk.Frame(body, bg=PANEL, padx=10, pady=14, highlightthickness=1, highlightbackground=BORDER)
        nav.pack(side="left", fill="y")
        tk.Label(
            nav,
            text="WORKSPACE",
            bg=PANEL,
            fg=MUTED,
            font=(UI_FONT, 8, "bold"),
        ).pack(anchor="w", padx=8, pady=(2, 12))

        self.main = ttk.Frame(body, padding=18)
        self.main.pack(side="left", fill="both", expand=True, padx=(12, 0))

        pages = ("Forecast", "Event History", "Image Reader", "About")
        self.nav_buttons = {}
        for page_name in pages:
            button = RoundedButton(
                nav,
                text=page_name,
                command=lambda p=page_name: self.page(p),
            )
            button.pack(fill="x", pady=5)
            self.nav_buttons[page_name] = button

        tk.Frame(nav, bg=BORDER, height=1).pack(fill="x", padx=4, pady=13)
        tk.Label(
            nav,
            text="Your saved events\nstay on this device.",
            bg=PANEL,
            fg=MUTED,
            justify="left",
            font=(UI_FONT, 9),
        ).pack(anchor="w", padx=6, pady=3)

    # ---------------- DATA ----------------

    def load(self):
        try:
            if not DATA.exists():
                return []
            data = json.loads(DATA.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
            return []
        except (OSError, json.JSONDecodeError):
            return []

    def save(self):
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(json.dumps(self.events, indent=2), encoding="utf-8")

    @staticmethod
    def read_json_list(path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("The JSON file must contain a list of event objects.")
        if not all(isinstance(item, dict) for item in data):
            raise ValueError("Every event in the JSON list must be an object.")
        return data

    # ---------------- GENERAL UI ----------------

    def clear(self):
        for widget in self.main.winfo_children():
            widget.destroy()

    def section_title(self, title, subtitle=""):
        ttk.Label(self.main, text=title, style="Title.TLabel").pack(anchor="w")
        tk.Frame(self.main, bg=CYAN, height=3, width=54).pack(anchor="w", pady=(4, 5))
        if subtitle:
            ttk.Label(
                self.main,
                text=subtitle,
                style="Sub.TLabel",
                wraplength=1000
            ).pack(anchor="w", pady=(0, 11))

    def page(self, name):
        self.clear()
        self.active_page = name
        for page_name, button in getattr(self, "nav_buttons", {}).items():
            button.set_active(page_name == name)
        if name == "Forecast":
            self.forecast()
        elif name == "Event History":
            self.history()
        elif name == "Image Reader":
            self.reader()
        else:
            self.about()

    def make_text(self, parent, height=10):
        return tk.Text(
            parent,
            height=height,
            wrap="word",
            bg=PANEL,
            fg=WHITE,
            insertbackground=CYAN,
            selectbackground="#315c91",
            selectforeground="#ffffff",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=CYAN,
            padx=14,
            pady=12,
            font=(UI_FONT, 10),
        )

    # ---------------- FORECAST ----------------

    def forecast(self):
        self.section_title(
            "Thermodynamics",
            "Enter readings from the Twisted thermodynamics screen. The result is a rough in-game environment comparison, not a guaranteed tornado forecast."
        )

        self.vars = {}
        self.hodo = tk.StringVar(value="Unknown")

        content = ttk.Frame(self.main)
        content.pack(fill="both", expand=True)

        main_panel = tk.Frame(content, bg=PANEL, padx=12, pady=10, highlightthickness=1, highlightbackground=BORDER)
        main_panel.pack(fill="x", pady=(0, 11))

        tk.Label(main_panel, text="THERMODYNAMICS", bg=PANEL, fg=WHITE, font=(UI_FONT, 12, "bold")).pack(anchor="w", pady=(0, 7))

        fields = [
            ("TEMPERATURE °F", "temp", ORANGE),
            ("DEWPOINT °F", "dew", YELLOW),
            ("CAPE J/KG", "cape", GREEN),
            ("3CAPE J/KG", "cape3", RED),
            ("0–3KM LAPSE °C/KM", "lapse03", RED),
            ("3–6KM LAPSE °C/KM", "lapse36", YELLOW),
            ("PWAT IN", "pwat", RED),
            ("SURFACE RH %", "surfrh", YELLOW),
            ("700–500MB RH %", "rh700", ORANGE),
            ("SRH M²/S²", "srh", YELLOW),
            ("STP", "stp", GREEN),
            ("VTP", "vtp", RED),
        ]

        grid = tk.Frame(main_panel, bg=PANEL)
        grid.pack(fill="x")
        for i, (label, key, colour) in enumerate(fields):
            cell = tk.Frame(grid, bg=PANEL2, padx=11, pady=8, highlightthickness=1, highlightbackground=BORDER)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=5, pady=5)
            tk.Label(cell, text=label, bg=PANEL2, fg=WHITE, font=(UI_FONT, 9, "bold")).pack(side="left")
            variable = tk.StringVar()
            self.vars[key] = variable
            tk.Entry(
                cell,
                textvariable=variable,
                bg=PANEL2,
                fg=colour,
                insertbackground=CYAN,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=PANEL2,
                highlightcolor=CYAN,
                font=("Consolas", 12, "bold"),
                width=12,
                justify="right",
            ).pack(side="right")

        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        profile = tk.Frame(content, bg=PANEL, padx=12, pady=9, highlightthickness=1, highlightbackground=BORDER)
        profile.pack(fill="x", pady=(0, 9))
        tk.Label(profile, text="STORM PROFILE", bg=PANEL, fg=WHITE, font=(UI_FONT, 12, "bold")).pack(anchor="w")
        row = tk.Frame(profile, bg=PANEL)
        row.pack(fill="x", pady=4)
        tk.Label(row, text="Hodograph", bg=PANEL, fg=WHITE).pack(side="left")
        ttk.Combobox(
            row,
            textvariable=self.hodo,
            values=["Unknown", "Sickle", "Straight", "Curved", "Other"],
            state="readonly",
            width=15,
        ).pack(side="left", padx=10)
        tk.Label(row, text="Storm motion", bg=PANEL, fg=WHITE).pack(side="left", padx=(20, 5))
        motion = tk.StringVar()
        self.vars["motion"] = motion
        tk.Entry(row, textvariable=motion, bg=PANEL2, fg=GREEN, insertbackground=CYAN, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=CYAN, font=("Consolas", 11), width=18).pack(side="left", ipady=6)

        buttons = ttk.Frame(content)
        buttons.pack(fill="x", pady=5)
        RoundedButton(buttons, text="Generate estimate", command=self.calculate).pack(side="left", padx=3)
        RoundedButton(buttons, text="Clear readings", command=self.clear_readings).pack(side="left", padx=3)
        RoundedButton(buttons, text="Save as observed event", command=self.add_event).pack(side="left", padx=3)

        self.output = self.make_text(content, height=6)
        self.output.pack(fill="both", expand=True, pady=6)
        self.output.insert("1.0", "Your forecast will appear here.")

    def clear_readings(self):
        for variable in self.vars.values():
            variable.set("")
        self.hodo.set("Unknown")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", "Readings cleared.")
        self.last = None

    def number(self, key):
        variable = self.vars.get(key)
        if variable is None:
            return None
        try:
            raw = variable.get().replace(",", "").strip()
            return float(raw) if raw else None
        except (ValueError, AttributeError):
            return None

    def calculate(self):
        entered = {key: self.number(key) for key in self.vars if key != "motion"}
        if not any(value is not None for value in entered.values()):
            messagebox.showinfo("Twisted Forecaster", "Enter at least one thermodynamic value first.")
            return

        def n(key):
            value = entered.get(key)
            return value if value is not None else 0.0

        cape = n("cape")
        cape3 = n("cape3")
        srh = n("srh")
        stp = n("stp")
        vtp = n("vtp")
        midrh = n("rh700")
        surfrh = n("surfrh")
        lapse03 = n("lapse03")

        score = (
            (2 if cape >= 2500 else 1 if cape >= 1000 else 0)
            + (2 if srh >= 200 else 1 if srh >= 100 else 0)
            + (2 if stp >= 4 else 1 if stp >= 1 else 0)
            + (2 if vtp >= 2 else 1 if vtp >= 0.5 else 0)
            + (1 if cape3 >= 100 else 0)
            + (1 if midrh >= 60 and surfrh >= 60 else 0)
            + (1 if self.hodo.get() == "Sickle" else 0)
        )

        level = (
            "HIGHER ENVIRONMENT SIGNAL" if score >= 9 else
            "MODERATE ENVIRONMENT SIGNAL" if score >= 6 else
            "SOME SUPPORTIVE SIGNALS" if score >= 3 else
            "LIMITED SUPPORTIVE SIGNALS"
        )

        notes = []
        if cape >= 1500 and srh >= 100:
            notes.append("CAPE and SRH provide supportive environmental signals.")
        if stp >= 4 and vtp >= 1.5:
            notes.append("STP and VTP are elevated in the entered game profile.")
        if lapse03 >= 8:
            notes.append("The 0–3 km lapse rate is steep in this entered profile.")
        if self.hodo.get() == "Sickle":
            notes.append("Sickle hodograph selected.")
        if not notes:
            notes.append("The entered values do not support a reliable shape estimate.")

        wind_text = self.estimate_wind()
        summary = (
            f"ENVIRONMENT: {level}\n\n"
            f"ENVIRONMENT SCORE: {score}/11\n\n"
            "ENVIRONMENT NOTES:\n"
            + "\n".join("• " + note for note in notes)
            + "\n\n" + wind_text
            + "\n\nIMPORTANT: This does not predict an EF rating. EF ratings are based on damage, not simply thermodynamic values or a probe/DOW reading."
            + "\n\nDisclaimer: This is an unofficial community heuristic, not an official Twisted formula. Actual in-game outcomes can differ significantly."
        )

        self.output.delete("1.0", "end")
        self.output.insert("1.0", summary)

        self.last = {
            "created": datetime.now().isoformat(timespec="seconds"),
            "values": {key: variable.get() for key, variable in self.vars.items()},
            "hodograph": self.hodo.get(),
            "summary": level,
            "forecast_notes": notes,
        }

    # ---------------- WIND COMPARISON ----------------

    def estimate_wind(self):
        current = {key: self.number(key) for key in ["cape", "cape3", "srh", "stp", "vtp"]}
        usable = []

        for event in self.events:
            # Special/boosted runs are deliberately excluded from normal-server comparisons.
            server_type = event.get("server_type", "Normal/Public")
            if server_type != "Normal/Public":
                continue

            try:
                raw_wind = event.get("wind", event.get("wind_mph", ""))
                wind = float(str(raw_wind).replace(",", "").strip())
                values = event.get("values", {})
                distance = 0.0
                count = 0

                scales = {"cape": 3000, "cape3": 200, "srh": 300, "stp": 5, "vtp": 3}
                for key, value in current.items():
                    if value is None:
                        continue
                    old_raw = values.get(key)
                    if old_raw in (None, ""):
                        continue
                    old = float(str(old_raw).replace(",", "").strip())
                    distance += ((value - old) / scales[key]) ** 2
                    count += 1

                if count >= 3:
                    usable.append((distance / count, wind, event))
            except (ValueError, TypeError):
                continue

        usable.sort(key=lambda item: item[0])
        if len(usable) < 3:
            return (
                "NORMAL-SERVER WIND COMPARISON: Not enough comparable personal records.\n"
                "Save at least 3 normal/public events with a measured wind speed "
                "and at least 3 matching thermodynamic values. Boosted events and "
                "the separate research library are not mixed into this estimate."
            )

        closest = usable[:5]
        weights = [1 / max(distance, 0.01) for distance, wind, event in closest]
        mph = sum(wind * weight for (distance, wind, event), weight in zip(closest, weights)) / sum(weights)
        kmh = mph * 1.609344

        return (
            "EXPERIMENTAL NORMAL-SERVER COMPARISON:\n"
            f"{mph:.0f} MPH  |  {kmh:.0f} KM/H\n"
            f"Based on {len(closest)} similar normal/public events in your own history.\n"
            "This is a comparison of stored game reports, not a prediction or guaranteed wind speed."
        )

    # ---------------- EVENT HISTORY ----------------

    def history(self):
        self.section_title(
            "Event History",
            "Your own saved events are kept in one local file. Import replaces the list; Add to History appends another JSON list."
        )

        bar = ttk.Frame(self.main)
        bar.pack(fill="x", pady=(0, 10))
        RoundedButton(bar, text="Export History", command=self.export).pack(side="left", padx=3)
        RoundedButton(bar, text="Import History", command=self.import_file).pack(side="left", padx=3)
        RoundedButton(bar, text="Add to History", command=self.add_history_file).pack(side="left", padx=3)
        RoundedButton(bar, text="Reset History", command=self.reset_history).pack(side="left", padx=3)
        RoundedButton(bar, text="Delete Selected", command=self.delete_selected).pack(side="left", padx=3)

        columns = ("date", "server", "summary", "rating", "shape", "wind")
        table_frame = ttk.Frame(self.main)
        table_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        column_info = [
            ("date", "Date", 145),
            ("server", "Server type", 125),
            ("summary", "Environment", 195),
            ("rating", "Rating", 95),
            ("shape", "Shape", 105),
            ("wind", "Wind MPH", 95),
        ]
        for col, label, width in column_info:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=70)

        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self.show_selected_event)

        self.event_details = self.make_text(self.main, height=8)
        self.event_details.pack(fill="x", pady=(10, 4))
        self.event_details.insert("1.0", "Select an event to view its saved details.")
        self.event_details.configure(state="disabled")

        ttk.Label(self.main, text=f"Single master file: {DATA}", style="Sub.TLabel").pack(anchor="w", pady=6)
        self.refresh()

    def refresh(self):
        if not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        for i, event in enumerate(self.events):
            wind = event.get("wind", event.get("wind_mph", ""))
            self.tree.insert(
                "", "end", iid=str(i),
                values=(
                    str(event.get("created", event.get("timestamp", "")))[:16],
                    event.get("server_type", "Normal/Public"),
                    event.get("summary", ""),
                    event.get("rating", ""),
                    event.get("shape", ""),
                    wind,
                ),
            )

    def show_selected_event(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        try:
            record = self.events[int(selection[0])]
        except (ValueError, IndexError):
            return
        detail = self.format_user_event(record)
        self.event_details.configure(state="normal")
        self.event_details.delete("1.0", "end")
        self.event_details.insert("1.0", detail)
        self.event_details.configure(state="disabled")

    @staticmethod
    def format_user_event(event):
        values = event.get("values", {})
        lines = [
            f"Date: {event.get('created', event.get('timestamp', 'Unknown'))}",
            f"Server type: {event.get('server_type', 'Normal/Public')}",
            f"Environment: {event.get('summary', 'Not recorded')}",
            f"Rating: {event.get('rating', 'Not rated')}",
            f"Shape: {event.get('shape', 'Not recorded')}",
            f"Wind: {event.get('wind', event.get('wind_mph', 'Not recorded'))} MPH",
            f"Wind source: {event.get('wind_source', 'Not specified')}",
            f"Width: {event.get('width', event.get('notes', 'Not recorded'))}",
            f"Hodograph: {event.get('hodograph', 'Unknown')}",
            "Thermodynamics:",
        ]
        for key, value in values.items():
            lines.append(f"  {key}: {value}")
        if event.get("notes") and event.get("width"):
            lines.append(f"Notes: {event.get('notes')}")
        if event.get("source_url"):
            lines.append(f"Source: {event.get('source_url')}")
        return "\n".join(lines)

    def add_event(self):
        if not self.last:
            messagebox.showinfo("Twisted Forecaster", "Generate a forecast first.")
            return

        dialog = tk.Toplevel(self)
        dialog.title("Observed event")
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)

        entries = {}
        row = 0
        form_fields = [
            ("Observed rating (optional)", "rating"),
            ("Observed shape (optional)", "shape"),
            ("Measured wind MPH (optional)", "wind"),
            ("Width (optional)", "width"),
            ("Notes (optional)", "notes"),
            ("Reference URL (optional)", "source_url"),
        ]
        for label, key in form_fields:
            tk.Label(dialog, text=label, bg=BG, fg=WHITE).grid(row=row, column=0, padx=12, pady=6, sticky="w")
            entry = tk.Entry(dialog, width=38, bg=PANEL2, fg=WHITE, insertbackground=CYAN, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=CYAN)
            entry.grid(row=row, column=1, padx=12, pady=6, sticky="ew")
            entries[key] = entry
            row += 1

        tk.Label(dialog, text="Server type", bg=BG, fg=WHITE).grid(row=row, column=0, padx=12, pady=6, sticky="w")
        server_var = tk.StringVar(value="Normal/Public")
        ttk.Combobox(dialog, textvariable=server_var, values=["Normal/Public", "Private", "Boosted/Custom", "Unknown"], state="readonly", width=35).grid(row=row, column=1, padx=12, pady=6, sticky="ew")
        row += 1

        tk.Label(dialog, text="Wind source", bg=BG, fg=WHITE).grid(row=row, column=0, padx=12, pady=6, sticky="w")
        wind_source_var = tk.StringVar(value="Probe")
        ttk.Combobox(dialog, textvariable=wind_source_var, values=["Probe", "DOW", "Mesonet", "Damage estimate", "Other/Unknown"], state="readonly", width=35).grid(row=row, column=1, padx=12, pady=6, sticky="ew")
        row += 1

        def done():
            wind_raw = entries["wind"].get().strip()
            if wind_raw:
                try:
                    wind_value = float(wind_raw.replace(",", ""))
                    if wind_value <= 0 or wind_value > 1000:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("Invalid wind speed", "Enter a positive wind speed in MPH, or leave it blank.", parent=dialog)
                    return

            event = dict(self.last)
            event.update({key: entry.get().strip() for key, entry in entries.items()})
            event["server_type"] = server_var.get()
            event["wind_source"] = wind_source_var.get() if wind_raw else "Not recorded"
            event["record_source"] = "User-recorded"
            self.events.append(event)
            try:
                self.save()
            except OSError as error:
                messagebox.showerror("Save failed", str(error), parent=dialog)
                return
            dialog.destroy()
            self.page("Event History")

        buttons = ttk.Frame(dialog)
        buttons.grid(row=row, column=0, columnspan=2, pady=12, sticky="e")
        RoundedButton(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=4)
        RoundedButton(buttons, text="Save event", command=done).pack(side="right", padx=4)

    def export(self):
        path = filedialog.asksaveasfilename(
            title="Export event history",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            initialfile="TwistedForecaster_history.json",
        )
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(self.events, indent=2), encoding="utf-8")
            messagebox.showinfo("Export History", f"Exported {len(self.events)} events.")
        except OSError as error:
            messagebox.showerror("Export failed", str(error))

    def import_file(self):
        path = filedialog.askopenfilename(title="Import history (replace current list)", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            data = self.read_json_list(path)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            messagebox.showerror("Import History", str(error))
            return
        if not messagebox.askyesno("Replace History", f"Replace your current {len(self.events)} events with {len(data)} imported events?\n\nThis cannot be undone."):
            return
        old = self.events
        self.events = data
        try:
            self.save()
        except OSError as error:
            self.events = old
            messagebox.showerror("Import failed", str(error))
            return
        self.page("Event History")
        messagebox.showinfo("Import History", f"Imported {len(data)} events.")

    def add_history_file(self):
        path = filedialog.askopenfilename(title="Add another history list", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            data = self.read_json_list(path)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            messagebox.showerror("Add to History", str(error))
            return
        if not messagebox.askyesno("Add to History", f"Append {len(data)} events to your current {len(self.events)} events?"):
            return
        old = list(self.events)
        self.events.extend(data)
        try:
            self.save()
        except OSError as error:
            self.events = old
            messagebox.showerror("Add to History", str(error))
            return
        self.page("Event History")
        messagebox.showinfo("Add to History", f"Added {len(data)} events. Total: {len(self.events)}.")

    def reset_history(self):
        if not self.events:
            messagebox.showinfo("Reset History", "Your event history is already empty.")
            return
        if not messagebox.askyesno("Reset History", f"Permanently delete all {len(self.events)} saved events?\n\nThis cannot be undone."):
            return
        old = list(self.events)
        self.events = []
        try:
            self.save()
        except OSError as error:
            self.events = old
            messagebox.showerror("Reset History", str(error))
            return
        self.page("Event History")
        messagebox.showinfo("Reset Complete", "All saved event history has been cleared.")

    def delete_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Delete Selected", "Select an event first.")
            return
        index = int(selection[0])
        if not messagebox.askyesno("Delete Selected", "Delete the selected event? This cannot be undone."):
            return
        removed_event = self.events.pop(index)
        try:
            self.save()
        except OSError as error:
            self.events.insert(index, removed_event)
            messagebox.showerror("Delete failed", str(error))
            return
        self.refresh()
        self.event_details.configure(state="normal")
        self.event_details.delete("1.0", "end")
        self.event_details.insert("1.0", "Select an event to view its saved details.")
        self.event_details.configure(state="disabled")

    # ---------------- IMAGE READER ----------------

    def reader(self):
        self.section_title(
            "Image Reader",
            "Select a Twisted thermodynamics screenshot and transfer recognised readings to Forecast. Check every OCR value before using it."
        )

        if not OCR_AVAILABLE:
            ttk.Label(
                self.main,
                text="OCR Python packages are missing. Install them with:\npython -m pip install pillow pytesseract\n\nYou must also install the Tesseract OCR program separately.",
                style="Sub.TLabel",
                justify="left",
            ).pack(anchor="w", pady=10)

        self.image_label = ttk.Label(self.main, text="No screenshot selected", style="Sub.TLabel")
        self.image_label.pack(anchor="w", pady=12)
        RoundedButton(self.main, text="Choose screenshot", command=self.pick_image).pack(anchor="w", pady=5)
        RoundedButton(self.main, text="Read screenshot", command=self.read_image).pack(anchor="w", pady=5)
        RoundedButton(self.main, text="Import recognised values", command=self.import_values).pack(anchor="w", pady=5)

        self.ocr_text = self.make_text(self.main, height=18)
        self.ocr_text.pack(fill="both", expand=True, pady=10)

    def pick_image(self):
        path = filedialog.askopenfilename(
            title="Choose thermodynamics screenshot",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.webp"), ("All files", "*.*")],
        )
        if path:
            self.image_path = path
            self.image_label.configure(text="Selected: " + Path(path).name)

    def read_image(self):
        if not OCR_AVAILABLE:
            messagebox.showerror("OCR unavailable", "Install Pillow and pytesseract first, then install the Tesseract OCR program.")
            return
        if not self.image_path:
            messagebox.showinfo("Image Reader", "Choose a screenshot first.")
            return
        if sys.platform.startswith("linux") and not shutil.which("tesseract"):
            messagebox.showerror(
                "Tesseract not installed",
                "Install the system Tesseract OCR package first.\n\n"
                "Ubuntu/Debian: sudo apt install tesseract-ocr\n"
                "Fedora: sudo dnf install tesseract\n"
                "Arch: sudo pacman -S tesseract"
            )
            return
        try:
            image = Image.open(self.image_path).convert("RGB")
            image = ImageEnhance.Contrast(image).enhance(1.6)
            image = image.filter(ImageFilter.SHARPEN)
            raw_text = pytesseract.image_to_string(image)
            text = raw_text.upper()
            self.ocr_text.delete("1.0", "end")
            self.ocr_text.insert("1.0", raw_text)
            self.recognised = {}
            for key, pattern in OCR_PATTERNS.items():
                match = re.search(pattern, text)
                if match:
                    self.recognised[key] = match.group(1)
            messagebox.showinfo("OCR complete", f"Recognised {len(self.recognised)} readings.\nCheck the values before importing.")
        except Exception as error:
            messagebox.showerror(
                "OCR error",
                f"{error}\n\nMake sure Tesseract OCR is installed. If it is installed in a custom location, configure pytesseract.pytesseract.tesseract_cmd near the imports."
            )

    def import_values(self):
        if not self.recognised:
            messagebox.showinfo("Image Reader", "Read a screenshot first.")
            return
        recognised = dict(self.recognised)
        self.page("Forecast")
        for key, value in recognised.items():
            if key in self.vars:
                self.vars[key].set(value)
        messagebox.showinfo("Import complete", f"Imported {len(recognised)} readings. Check them for OCR mistakes.")

    # ---------------- ABOUT ----------------

    def about(self):
        self.section_title("About & Disclaimer")

        text = (
            "Twisted Forecaster is an unofficial community utility. It is not affiliated with or endorsed by the Twisted developers.\n\n"
            "WHAT IS INCLUDED\n\n"
            "• Forecast: enter thermodynamics and compare against your own saved normal/public-server events.\n"
            "• Event History: one local JSON file, with export, replace-import, append-import and reset.\n"
            "• Image Reader: optional OCR for screenshots of the in-game thermodynamics panel.\n\n"
            "ACCURACY DISCLAIMER\n\n"
            "Forecasts are estimates based on entered Twisted [BETA] readings and saved events. They may not be accurate. The scoring logic is a simple community heuristic, not a verified game formula. It does not predict EF ratings. EF ratings are based on damage assessments.\n\n"
            "Probe readings, DOW readings, mesonet winds and damage-based estimates are different measurements. Do not compare them as if they were identical. Community reports and video claims may be incomplete or unverified.\n\n"
            "OCR may misread values. Always check imported readings before using them."
        )
        box = self.make_text(self.main, height=24)
        box.pack(fill="both", expand=True, pady=8)
        box.insert("1.0", text)
        box.configure(state="disabled")


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
