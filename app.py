import json
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

try:
    from PIL import Image, ImageEnhance, ImageFilter
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

DATA = Path.home() / "Documents" / "TwistedForecaster_events.json"
BG = "#3c414d"
PANEL = "#202228"
PANEL2 = "#292c34"
WHITE = "#83acff" # #f3f4f6
MUTED = "#a5a8b1"
GREEN = "#83acff"
ORANGE = "#83acff"
RED = "#83acff"
YELLOW = "#83acff"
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
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Twisted Forecaster")
        self.geometry("1080x760")
        self.minsize(850, 620)
        self.configure(bg=BG)
        self.events = self.load()
        self.last = None
        self.vars = {}
        self.hodo = tk.StringVar(value="Unknown")
        self.image_path = None
        self.recognised = {}
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure(
            "TLabel", background=BG, foreground=WHITE,
            font=("Segoe UI", 10)
        )
        style.configure(
            "Title.TLabel", font=("Segoe UI", 21, "bold"),
            foreground=WHITE
        )
        style.configure("Sub.TLabel", foreground=MUTED)
        style.configure("TButton", padding=8)
        style.configure(
            "Treeview", rowheight=28, background=PANEL,
            fieldbackground=PANEL, foreground=WHITE
        )
        style.configure(
            "Treeview.Heading", background=PANEL2,
            foreground=WHITE
        )
        header = ttk.Frame(self, padding=16)
        header.pack(fill="x")
        ttk.Label(
            header, text="TWISTED FORECASTER",
            style="Title.TLabel"
        ).pack(side="left")
        ttk.Label(
            header, text="Unofficial community tool",
            style="Sub.TLabel"
        ).pack(side="right")
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        nav = ttk.Frame(body, style="Panel.TFrame", padding=10)
        nav.pack(side="left", fill="y")
        self.main = ttk.Frame(body, padding=16)
        self.main.pack(
            side="left", fill="both", expand=True, padx=(12, 0)
        )
        for page in ("Forecast", "Event History", "Image Reader", "About"):
            ttk.Button(
                nav, text=page,
                command=lambda p=page: self.page(p)
            ).pack(fill="x", pady=5)

        self.page("Forecast")

    # ---------------- DATA ----------------
    def load(self):
        try:
            data = json.loads(DATA.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def save(self):
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(
            json.dumps(self.events, indent=2),
            encoding="utf-8"
        )

    # ---------------- GENERAL UI ----------------
    def clear(self):
        for widget in self.main.winfo_children():
            widget.destroy()

    def section_title(self, title, subtitle=""):
        ttk.Label(
            self.main, text=title,
            style="Title.TLabel"
        ).pack(anchor="w")
        if subtitle:
            ttk.Label(
                self.main, text=subtitle,
                style="Sub.TLabel", wraplength=850
            ).pack(anchor="w", pady=(4, 14))

    def page(self, name):
        self.clear()
        if name == "Forecast":
            self.forecast()
        elif name == "Event History":
            self.history()
        elif name == "Image Reader":
            self.reader()
        else:
            self.about()

    # ---------------- FORECAST ----------------
    def forecast(self):
        self.section_title(
            "Thermodynamics",
            "Enter readings from the Twisted thermodynamics screen."
        )
        self.vars = {}
        main_panel = tk.Frame(
            self.main, bg=PANEL, padx=14, pady=12
        )
        main_panel.pack(fill="x", pady=(0, 10))
        tk.Label(
            main_panel, text="THERMODYNAMICS",
            bg=PANEL, fg=WHITE,
            font=("Segoe UI", 13, "bold")
        ).pack(anchor="w", pady=(0, 10))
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
        ]
        grid = tk.Frame(main_panel, bg=PANEL)
        grid.pack(fill="x")
        for i, (label, key, colour) in enumerate(fields):
            cell = tk.Frame(
                grid, bg=PANEL2, padx=10, pady=9
            )
            cell.grid(
                row=i // 2, column=i % 2,
                sticky="ew", padx=4, pady=4
            )
            tk.Label(
                cell, text=label, bg=PANEL2,
                fg=WHITE, font=("Segoe UI", 10, "bold")
            ).pack(side="left")
            variable = tk.StringVar()
            self.vars[key] = variable
            tk.Entry(
                cell, textvariable=variable,
                bg=PANEL2, fg=colour,
                insertbackground=WHITE,
                relief="flat",
                font=("Consolas", 12, "bold"),
                width=12, justify="right"
            ).pack(side="right")

        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Composites
        composites = tk.Frame(
            self.main, bg=PANEL, padx=14, pady=12
        )
        composites.pack(fill="x", pady=(0, 10))
        tk.Label(
            composites, text="COMPOSITES",
            bg=PANEL, fg=WHITE,
            font=("Segoe UI", 13, "bold")
        ).pack(anchor="w", pady=(0, 8))
        composite_grid = tk.Frame(composites, bg=PANEL)
        composite_grid.pack(fill="x")
        for i, (label, key, colour) in enumerate([
            ("STP", "stp", GREEN),
            ("VTP", "vtp", RED)
        ]):
            cell = tk.Frame(
                composite_grid, bg=PANEL2,
                padx=12, pady=10
            )
            cell.grid(row=0, column=i, sticky="ew", padx=4)
            tk.Label(
                cell, text=label, bg=PANEL2,
                fg=WHITE, font=("Segoe UI", 12, "bold")
            ).pack(side="left")
            variable = tk.StringVar()
            self.vars[key] = variable
            tk.Entry(
                cell, textvariable=variable,
                bg=PANEL2, fg=colour,
                insertbackground=WHITE,
                relief="flat",
                font=("Consolas", 13, "bold"),
                width=10, justify="right"
            ).pack(side="right")

        composite_grid.columnconfigure(0, weight=1)
        composite_grid.columnconfigure(1, weight=1)
        # Storm profile
        profile = tk.Frame(
            self.main, bg=PANEL, padx=14, pady=10
        )
        profile.pack(fill="x", pady=(0, 8))
        tk.Label(
            profile, text="STORM PROFILE",
            bg=PANEL, fg=WHITE,
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")
        row = tk.Frame(profile, bg=PANEL)
        row.pack(fill="x", pady=7)
        tk.Label(
            row, text="Hodograph",
            bg=PANEL, fg=WHITE
        ).pack(side="left")
        ttk.Combobox(
            row, textvariable=self.hodo,
            values=["Unknown", "Sickle", "Straight", "Curved", "Other"],
            state="readonly", width=15
        ).pack(side="left", padx=10)
        tk.Label(
            row, text="Storm motion",
            bg=PANEL, fg=WHITE
        ).pack(side="left", padx=(20, 5))
        motion = tk.StringVar()
        self.vars["motion"] = motion
        tk.Entry(
            row, textvariable=motion,
            bg=PANEL2, fg=GREEN,
            insertbackground=WHITE,
            relief="flat", font=("Consolas", 11),
            width=18
        ).pack(side="left")
        # Buttons
        buttons = ttk.Frame(self.main)
        buttons.pack(fill="x", pady=5)
        ttk.Button(
            buttons, text="Generate estimate",
            command=self.calculate
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons, text="Clear readings",
            command=self.clear_readings
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons, text="Save as observed event",
            command=self.add_event
        ).pack(side="left", padx=3)

        # Results

        self.output = tk.Text(
            self.main, height=9, wrap="word",
            bg=PANEL, fg=WHITE,
            insertbackground=WHITE,
            relief="flat", padx=12, pady=10,
            font=("Segoe UI", 11)
        )
        self.output.pack(fill="both", expand=True, pady=8)
        self.output.insert("1.0", "Your forecast will appear here.")

    def clear_readings(self):
        for variable in self.vars.values():
            variable.set("")

        self.hodo.set("Unknown")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", "Readings cleared.")

    def number(self, key):
        try:
            return float(
                self.vars[key].get().replace(",", "").strip()
            )
        except (ValueError, AttributeError, KeyError):
            return None

    def calculate(self):
        def n(key):
            value = self.number(key)
            return value if value is not None else 0

        cape = n("cape")
        cape3 = n("cape3")
        srh = n("srh")
        stp = n("stp")
        vtp = n("vtp")
        midrh = n("rh700")
        surfrh = n("surfrh")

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
            notes.append("Cone or stovepipe may be possible.")

        if stp >= 4 and vtp >= 1.5:
            notes.append("A wider vortex may be possible.")

        if self.hodo.get() == "Sickle":
            notes.append("Sickle hodograph entered.")

        if not notes:
            notes.append("Shape cannot be reliably estimated.")

        wind_text = self.estimate_wind(score)

        summary = (
            f"ENVIRONMENT: {level}\n\n"
            f"ENVIRONMENT SCORE: {score}/11\n\n"
            "POSSIBLE SHAPE NOTES:\n"
            + "\n".join("• " + note for note in notes)
            + "\n\n"
            + wind_text
            + "\n\n"
            "Disclaimer: This is a community heuristic, "
            "not an official Twisted formula. Actual outcomes "
            "can differ significantly."
        )

        self.output.delete("1.0", "end")
        self.output.insert("1.0", summary)

        self.last = {
            "created": datetime.now().isoformat(timespec="seconds"),
            "values": {
                key: variable.get()
                for key, variable in self.vars.items()
            },
            "hodograph": self.hodo.get(),
            "summary": level
        }

    # ---------------- WIND ESTIMATE ----------------

    def estimate_wind(self, score):
        current = {
            key: self.number(key)
            for key in ["cape", "cape3", "srh", "stp", "vtp"]
        }

        scales = {
            "cape": 3000,
            "cape3": 200,
            "srh": 300,
            "stp": 5,
            "vtp": 3
        }

        usable = []

        for event in self.events:
            try:
                wind = float(event.get("wind", ""))
                values = event.get("values", {})

                distance = 0
                count = 0

                for key, value in current.items():
                    if value is None:
                        continue

                    try:
                        old = float(values.get(key, ""))
                    except (ValueError, TypeError):
                        continue

                    distance += ((value - old) / scales[key]) ** 2
                    count += 1

                if count >= 3:
                    usable.append((distance / count, wind))

            except (ValueError, TypeError):
                continue

        usable.sort(key=lambda item: item[0])

        # History-based estimate

        if len(usable) >= 3:
            closest = usable[:5]

            weights = [
                1 / max(distance, 0.01)
                for distance, wind in closest
            ]

            mph = sum(
                wind * weight
                for (distance, wind), weight in zip(closest, weights)
            ) / sum(weights)

            kmh = mph * 1.609344

            return (
                "EXPERIMENTAL WIND ESTIMATE (HISTORY-BASED):\n"
                f"{mph:.0f} MPH  |  {kmh:.0f} KM/H\n"
                f"Based on {len(closest)} similar saved events.\n"
                "This is a historical comparison, not a guarantee."
            )

        # Built-in fallback when history is empty or insufficient

        bands = [
            (40, 80),
            (50, 90),
            (60, 110),
            (65, 120),
            (70, 125),
            (75, 130),
            (80, 140),
            (85, 150),
            (90, 160),
            (95, 170),
            (100, 180),
            (105, 190)
        ]

        low, high = bands[max(0, min(score, 11))]

        low_kmh = round(low * 1.609344)
        high_kmh = round(high * 1.609344)

        return (
            "ROUGH WIND RANGE (BUILT-IN HEURISTIC):\n"
            f"{low}-{high} MPH  |  {low_kmh}-{high_kmh} KM/H\n"
            "Low confidence: based on entered readings only.\n"
            "This is not a measured wind speed or a verified "
            "Twisted formula.\n"
            "Save observed events with measured wind speeds to "
            "improve future comparisons."
        )

    # ---------------- EVENT HISTORY ----------------

    def history(self):
        self.section_title(
            "Event History",
            "Saved events include their thermodynamics to help "
            "improve future estimates."
        )
        bar = ttk.Frame(self.main)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            bar, text="Export History",
            command=self.export
        ).pack(side="left", padx=3)
        ttk.Button(
            bar, text="Import History",
            command=self.import_file
        ).pack(side="left", padx=3)
        ttk.Button(
            bar, text="Add to History",
            command=self.add_history_file
        ).pack(side="left", padx=3)
        ttk.Button(
            bar, text="Reset History",
            command=self.reset_history
        ).pack(side="left", padx=3)
        columns = (
            "date", "summary", "thermo",
            "rating", "shape", "wind"
        )
        table_frame = ttk.Frame(self.main)
        table_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            table_frame, columns=columns,
            show="headings", height=9
        )
        headings = [
            ("date", "Date", 135),
            ("summary", "Environment", 190),
            ("thermo", "Thermodynamics", 280),
            ("rating", "Rating", 85),
            ("shape", "Shape", 100),
            ("wind", "Wind MPH", 90)
        ]
        for col, label, width in headings:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=70)

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical",
            command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind(
            "<<TreeviewSelect>>",
            self.show_event_details
        )
        ttk.Label(
            self.main, text="SELECTED EVENT DETAILS",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", pady=(12, 5))
        self.event_details = tk.Text(
            self.main, height=11, wrap="word",
            bg=PANEL, fg=WHITE,
            insertbackground=WHITE,
            relief="flat", padx=10, pady=8,
            font=("Consolas", 10)
        )
        self.event_details.pack(fill="x", pady=(0, 8))
        self.event_details.insert(
            "1.0",
            "Select an event above to view its saved readings."
        )
        self.event_details.configure(state="disabled")
        ttk.Label(
            self.main, text=f"Stored locally: {DATA}",
            style="Sub.TLabel"
        ).pack(anchor="w", pady=5)
        self.refresh()

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for i, event in enumerate(self.events):
            values = event.get("values", {})
            thermo = (
                f"CAPE: {values.get('cape', '-')} | "
                f"3CAPE: {values.get('cape3', '-')} | "
                f"SRH: {values.get('srh', '-')} | "
                f"STP: {values.get('stp', '-')} | "
                f"VTP: {values.get('vtp', '-')}"
            )
            if not values:
                thermo = "No readings saved"

            self.tree.insert(
                "", "end", iid=str(i),
                values=(
                    event.get("created", "")[:16],
                    event.get("summary", ""),
                    thermo,
                    event.get("rating", ""),
                    event.get("shape", ""),
                    event.get("wind", "")
                )
            )

    def show_event_details(self, event=None):
        selected = self.tree.selection()
        if not selected:
            return

        index = int(selected[0])
        saved = self.events[index]
        values = saved.get("values", {})
        labels = {
            "temp": "Temperature °F",
            "dew": "Dewpoint °F",
            "cape": "CAPE J/kg",
            "cape3": "3CAPE J/kg",
            "lapse03": "0–3km Lapse °C/km",
            "lapse36": "3–6km Lapse °C/km",
            "pwat": "PWAT IN",
            "surfrh": "Surface RH %",
            "rh700": "700–500mb RH %",
            "srh": "SRH m²/s²",
            "stp": "STP",
            "vtp": "VTP",
            "motion": "Storm Motion"
        }
        lines = [
            f"Date: {saved.get('created', 'Unknown')}",
            f"Environment: {saved.get('summary', 'Unknown')}",
            f"Hodograph: {saved.get('hodograph', 'Unknown')}",
            "",
            "THERMODYNAMICS"
        ]
        for key, label in labels.items():
            lines.append(
                f"{label}: {values.get(key, 'Not entered')}"
            )
        
        lines.extend([
            "",
            "OBSERVED EVENT",
            f"Rating: {saved.get('rating', 'Not entered')}",
            f"Shape: {saved.get('shape', 'Not entered')}",
            f"Measured wind: {saved.get('wind', 'Not entered')} MPH",
            f"Width / notes: {saved.get('notes', 'Not entered')}"
        ])
        self.event_details.configure(state="normal")
        self.event_details.delete("1.0", "end")
        self.event_details.insert("1.0", "\n".join(lines))
        self.event_details.configure(state="disabled")

    def add_event(self):
        if not self.last:
            messagebox.showinfo(
                "Twisted Forecaster",
                "Generate a forecast first."
            )
            return

        dialog = tk.Toplevel(self)
        dialog.title("Observed event")
        dialog.configure(bg=BG)
        entries = {}
        for i, (label, key) in enumerate([
            ("Observed rating", "rating"),
            ("Observed shape", "shape"),
            ("Measured wind MPH", "wind"),
            ("Width / notes", "notes")
        ]):
            tk.Label(
                dialog, text=label,
                bg=BG, fg=WHITE
            ).grid(
                row=i, column=0,
                padx=10, pady=7, sticky="w"
            )
            entry = tk.Entry(dialog, width=30)
            entry.grid(row=i, column=1, padx=10, pady=7)
            entries[key] = entry

        def done():
            event = dict(self.last)
            event.update({
                key: entry.get()
                for key, entry in entries.items()
            })
            self.events.append(event)
            self.save()
            dialog.destroy()
            self.page("Event History")

        ttk.Button(
            dialog, text="Save event",
            command=done
        ).grid(row=4, column=1, pady=10, sticky="e")

    def export(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json")]
        )
        if path:
            Path(path).write_text(
                json.dumps(self.events, indent=2),
                encoding="utf-8"
            )
            messagebox.showinfo("Export", "Export complete.")

    def import_file(self):
        """Replace the current master history with an imported list."""
        path = filedialog.askopenfilename(
            title="Import History",
            filetypes=[("JSON History Files", "*.json")]
        )

        if not path:
            return

        try:
            data = json.loads(
                Path(path).read_text(encoding="utf-8")
            )
            if not isinstance(data, list):
                raise ValueError("Expected a JSON list of events.")

            if not all(isinstance(event, dict) for event in data):
                raise ValueError("The history file contains invalid events.")

            if not messagebox.askyesno(
                "Replace History",
                f"This will replace your current history with "
                f"{len(data)} imported events. Continue?"
            ):
                return

            self.events = data
            self.save()
            self.refresh()
            messagebox.showinfo(
                "Import Complete",
                f"Imported {len(data)} events."
            )

        except Exception as error:
            messagebox.showerror("Import Error", str(error))

    def add_history_file(self):
        """Append an imported list to the current master history."""
        path = filedialog.askopenfilename(
            title="Add to History",
            filetypes=[("JSON History Files", "*.json")]
        )

        if not path:
            return

        try:
            data = json.loads(
                Path(path).read_text(encoding="utf-8")
            )
            if not isinstance(data, list):
                raise ValueError("Expected a JSON list of events.")

            if not all(isinstance(event, dict) for event in data):
                raise ValueError("The history file contains invalid events.")

            if not messagebox.askyesno(
                "Add History",
                f"Add {len(data)} imported events to your "
                f"existing {len(self.events)} events?"
            ):
                return

            self.events.extend(data)
            self.save()
            self.refresh()
            messagebox.showinfo(
                "History Updated",
                f"Added {len(data)} events successfully."
            )

        except Exception as error:
            messagebox.showerror("Import Error", str(error))

    def reset_history(self):
        if not self.events:
            messagebox.showinfo(
                "Reset History",
                "Your event history is already empty."
            )
            return

        confirm = messagebox.askyesno(
            "Reset History",
            f"Are you sure you want to permanently delete "
            f"all {len(self.events)} saved events?\n\n"
            "This cannot be undone."
        )
        if not confirm:
           return

        self.events = []
        self.save()
        self.refresh()
        self.event_details.configure(state="normal")
        self.event_details.delete("1.0", "end")
        self.event_details.insert("1.0", "Event history has been reset.")
        self.event_details.configure(state="disabled")
        messagebox.showinfo(
            "Reset Complete",
            "All event history has been cleared."
        )

    # ---------------- IMAGE READER ----------------
    def reader(self):
        self.section_title(
            "Image Reader",
            "Select a Twisted thermodynamics screenshot and "
            "transfer recognised readings to Forecast."
        )
        if not OCR_AVAILABLE:
            ttk.Label(
                self.main,
                text="OCR packages are missing. Run:\n"
                     "python -m pip install pillow pytesseract",
                style="Sub.TLabel"
            ).pack(anchor="w", pady=10)

        self.image_label = ttk.Label(
            self.main, text="No screenshot selected",
            style="Sub.TLabel"
        )
        self.image_label.pack(anchor="w", pady=12)
        ttk.Button(
            self.main, text="Choose screenshot",
            command=self.pick_image
        ).pack(anchor="w", pady=5)
        ttk.Button(
            self.main, text="Read screenshot",
            command=self.read_image
        ).pack(anchor="w", pady=5)
        ttk.Button(
            self.main, text="Import recognised values",
            command=self.import_values
        ).pack(anchor="w", pady=5)
        self.ocr_text = tk.Text(
            self.main, height=14,
            bg=PANEL, fg=WHITE,
            insertbackground=WHITE,
            relief="flat", font=("Consolas", 10)
        )
        self.ocr_text.pack(fill="both", expand=True, pady=10)

    def pick_image(self):
        path = filedialog.askopenfilename(
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.webp")
            ]
        )
        if path:
            self.image_path = path
            self.image_label.configure(
                text="Selected: " + Path(path).name
            )

    def read_image(self):
        if not OCR_AVAILABLE:
            messagebox.showerror(
                "OCR unavailable",
                "Install pillow and pytesseract first."
            )
            return

        if not self.image_path:
            messagebox.showinfo(
                "Image Reader",
                "Choose a screenshot first."
            )
            return

        try:
            image = Image.open(self.image_path).convert("RGB")
            image = ImageEnhance.Contrast(image).enhance(1.5)
            image = image.filter(ImageFilter.SHARPEN)
            text = pytesseract.image_to_string(image).upper()
            self.ocr_text.delete("1.0", "end")
            self.ocr_text.insert("1.0", text)
            self.recognised = {}
            for key, pattern in OCR_PATTERNS.items():
                match = re.search(pattern, text)
                if match:
                    self.recognised[key] = match.group(1)

            messagebox.showinfo(
                "OCR complete",
                f"Recognised {len(self.recognised)} readings.\n"
                "Check the results before importing."
            )

        except Exception as error:
            messagebox.showerror(
                "OCR error",
                str(error) + "\n\n"
                "Make sure Tesseract OCR is installed."
            )

    def import_values(self):
        if not self.recognised:
            messagebox.showinfo(
                "Image Reader",
                "Read a screenshot first."
            )
            return

        self.page("Forecast")
        for key, value in self.recognised.items():
            if key in self.vars:
                self.vars[key].set(value)

        messagebox.showinfo(
            "Import complete",
            f"Imported {len(self.recognised)} readings.\n"
            "Please check them for OCR mistakes."
        )

    # ---------------- ABOUT ----------------
    def about(self):
        self.section_title("About & Disclaimer")
        text = (
            "Twisted Forecaster is an unofficial community utility.\n\n"
            "DISCLAIMER\n\n"
            "Forecasts are estimates based on entered Twisted [BETA] "
            "readings and saved events. They may not be accurate. "
            "Actual tornado strength, shape, size, wind speed and "
            "behaviour can differ significantly.\n\n"
            "The scoring logic is a simple community heuristic, "
            "not a verified game formula. Wind estimates use "
            "similar saved events when enough data is available. "
            "Otherwise, a rough built-in estimate is displayed.\n\n"
            "OCR may misread values. Always check imported readings.\n\n\n"
            "Twisted Foreacter was made by ChatGPT and BlueDogWX."
        )
        tk.Label(
            self.main, text=text,
            bg=PANEL, fg=WHITE,
            justify="left", wraplength=800,
            padx=18, pady=18,
            font=("Segoe UI", 11)
        ).pack(fill="x", anchor="w")

if __name__ == "__main__":
    App().mainloop()