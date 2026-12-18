"""Desktop GUI that builds the C++ high-pass filter and runs its executables."""

import os
import queue
import re
import shutil
import subprocess
import threading
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, ttk

import customtkinter as ctk
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
BIN_DIR = BUILD_DIR / "Release"
INPUT_DIR = ROOT / "data" / "input"
OUTPUT_DIR = ROOT / "data" / "output"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp")
KERNEL_SIZES = (3, 5, 7, 9, 11)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

COLORS = {
    "canvas": "#1B1B1B",
    "panel": "#232323",
    "field": "#2C2C2C",
    "field_hover": "#353535",
    "selected": "#474747",
    "border": "#3A3A3A",
    "text": "#ECECEC",
    "text2": "#A8A8A8",
    "text3": "#8C8C8C",
    "disabled": "#5E5E5E",
    "accent": "#D9A441",
    "accent_hover": "#E6B65C",
    "on_accent": "#1B1B1B",
    "ok": "#5FB37A",
    "error": "#E5685B",
}


@dataclass(frozen=True)
class Backend:
    key: str
    label: str
    target: str
    source: str
    workers_label: str


BACKENDS = (
    Backend("seq", "Sequential", "hpf_seq", "sequential/main.cpp", ""),
    Backend("omp", "OpenMP", "hpf_omp", "openmp/main.cpp", "Threads"),
    Backend("mpi", "MPI", "hpf_mpi", "mpi/main.cpp", "Processes"),
)
BACKEND_BY_KEY = {b.key: b for b in BACKENDS}

# OpenMP schedules: (key, clause). Each runs build/Release/hpf_omp_<key>.exe, which CMake builds
# from openmp/main.cpp with only its schedule(...) clause replaced (see cmake/omp_schedule.cmake).
SCHEDULES = (("static", "static"), ("dynamic16", "dynamic, 16"), ("dynamic1", "dynamic, 1"),
             ("guided", "guided"))
SCHEDULE_KEY_BY_CLAUSE = {clause: key for key, clause in SCHEDULES}
SCHEDULE_CLAUSE = dict(SCHEDULES)
SCHEDULE_TARGETS = [f"hpf_omp_{key}" for key, _ in SCHEDULES]


# ----------------------------------------------------------------------------- toolchain


def find_cmake():
    found = shutil.which("cmake")
    if found:
        return found
    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    vswhere = Path(program_files_x86) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.exists():
        return None
    result = subprocess.run(
        [str(vswhere), "-all", "-prerelease", "-property", "installationPath"],
        capture_output=True, text=True, creationflags=NO_WINDOW,
    )
    for line in result.stdout.splitlines():
        candidate = Path(line.strip()) / "Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
        if candidate.exists():
            return str(candidate)
    return None


def find_mpiexec():
    found = shutil.which("mpiexec")
    if found:
        return found
    candidates = [Path(os.environ.get("MSMPI_BIN", "")) / "mpiexec.exe",
                  Path(r"C:\Program Files\Microsoft MPI\Bin\mpiexec.exe")]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def has_main(backend):
    source = ROOT / backend.source
    if not source.exists():
        return False
    return re.search(r"\bint\s+main\s*\(", source.read_text(encoding="utf-8", errors="replace")) is not None


def newest_source_time(backend):
    paths = [ROOT / backend.source, *(ROOT / "common").glob("*.*")]
    return max(p.stat().st_mtime for p in paths if p.exists())


def backend_state(backend):
    """Returns (runnable, note) for a backend."""
    if not has_main(backend):
        return False, "not implemented"
    if backend.key == "mpi" and find_mpiexec() is None:
        return False, "MS-MPI not installed"
    exe = BIN_DIR / f"{backend.target}.exe"
    if not exe.exists():
        return False, "not built"
    if exe.stat().st_mtime < newest_source_time(backend):
        return True, "out of date, rebuild"
    return True, ""


def schedule_exe(key):
    return BIN_DIR / f"hpf_omp_{key}.exe"


def schedules_state():
    """Returns (built, note) for the OpenMP schedule variants."""
    exes = [schedule_exe(key) for key, _ in SCHEDULES]
    if not all(exe.exists() for exe in exes):
        return False, "schedules not built"
    if min(exe.stat().st_mtime for exe in exes) < newest_source_time(BACKEND_BY_KEY["omp"]):
        return True, "schedules out of date, rebuild"
    return True, ""


def high_pass_kernel(size):
    """Mirror of makeHighPassKernel in common/kernel.cpp, for the preview only."""
    center = size // 2
    weights = [[0] * size for _ in range(size)]
    for i in range(size):
        weights[center][i] = -1
        weights[i][center] = -1
    weights[center][center] = 4 * center
    return weights


def parse_time_ms(text):
    for pattern in (r"total=([\d.]+)\s*ms", r"time=([\d.]+)\s*ms"):
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None


def short_paths(text):
    """Shows paths inside the project relative to it, so log lines stay readable."""
    return text.replace(str(ROOT) + os.sep, "").replace(str(ROOT), ".")


# ----------------------------------------------------------------------------- widgets


class Segmented(ctk.CTkFrame):
    """Segmented control whose segments can be disabled one by one."""

    def __init__(self, master, options, command, font):
        super().__init__(master, fg_color=COLORS["field"], border_width=1,
                         border_color=COLORS["border"], corner_radius=6)
        self.command = command
        self.value = None
        self.buttons = {}
        for index, (value, label) in enumerate(options):
            button = ctk.CTkButton(
                self, text=label, font=font, height=30, corner_radius=4, border_width=0,
                fg_color="transparent", hover_color=COLORS["field_hover"],
                text_color=COLORS["text2"], text_color_disabled=COLORS["disabled"],
                command=lambda v=value: self.set(v, notify=True),
            )
            left = 3 if index == 0 else 1
            right = 3 if index == len(options) - 1 else 1
            button.grid(row=0, column=index, sticky="ew", padx=(left, right), pady=3)
            self.grid_columnconfigure(index, weight=1, uniform="segment")
            self.buttons[value] = button

    def set(self, value, notify=False):
        self.value = value
        for option, button in self.buttons.items():
            selected = option == value
            button.configure(fg_color=COLORS["selected"] if selected else "transparent",
                             hover_color=COLORS["selected"] if selected else COLORS["field_hover"],
                             text_color=COLORS["text"] if selected else COLORS["text2"])
        if notify:
            self.command(value)

    def set_enabled(self, value, enabled):
        self.buttons[value].configure(state="normal" if enabled else "disabled")


# ----------------------------------------------------------------------------- app


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=COLORS["canvas"])
        self.title("High-Pass Filter")
        self.geometry("1360x820")
        self.minsize(1100, 680)
        self.after(0, lambda: self.state("zoomed"))

        families = set(tkfont.families(self))
        self.ui_family = "Segoe UI Variable Text" if "Segoe UI Variable Text" in families else "Segoe UI"
        self.mono_family = "Cascadia Mono" if "Cascadia Mono" in families else "Consolas"
        self.font = ctk.CTkFont(self.ui_family, 14)
        self.font_small = ctk.CTkFont(self.ui_family, 13)
        self.font_strong = ctk.CTkFont(self.ui_family, 15, "bold")
        self.font_heading = ctk.CTkFont(self.ui_family, 15, "bold")
        self.font_title = ctk.CTkFont(self.ui_family, 16, "bold")
        self.font_mono = ctk.CTkFont(self.mono_family, 13)
        self.font_time = ctk.CTkFont(self.mono_family, 14, "bold")
        self.font_result = ctk.CTkFont(self.mono_family, 30, "bold")
        self.font_result_detail = ctk.CTkFont(self.ui_family, 15)

        self.events = queue.Queue()
        self.busy = False
        self.input_path = None
        self.input_image = None
        self.output_path = None
        self.output_image = None
        self.output_label = ""
        self.view_mode = "side"
        self.wipe = 0.5
        self.wipe_box = None
        self.photo = None
        self.fit_cache = {}
        self.history = []
        self.states = {}
        self.schedules = (False, "")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_toolbar()
        self._build_rail()
        self._build_viewer()
        self._build_bottom_panel()
        self._build_status_bar()
        self._style_tables()
        self._bind_shortcuts()

        self.refresh_backends()
        self.refresh_samples()
        self.poll_id = self.after(50, self._poll_events)

    def destroy(self):
        self.after_cancel(self.poll_id)
        super().destroy()

    # -- layout --------------------------------------------------------------

    def _separator(self, master, **grid):
        line = ctk.CTkFrame(master, height=1, fg_color=COLORS["border"], corner_radius=0)
        line.grid(sticky="ew", **grid)
        return line

    def _secondary_button(self, master, text, command, **kwargs):
        return ctk.CTkButton(
            master, text=text, command=command, font=self.font, height=34, corner_radius=6,
            fg_color=COLORS["field"], hover_color=COLORS["field_hover"], border_width=1,
            border_color=COLORS["border"], text_color=COLORS["text"],
            text_color_disabled=COLORS["disabled"], **kwargs,
        )

    def _ghost_button(self, master, text, command, width):
        return ctk.CTkButton(master, text=text, command=command, font=self.font_small, width=width,
                             height=28, corner_radius=6, fg_color="transparent",
                             hover_color=COLORS["field_hover"], text_color=COLORS["text2"])

    def _heading(self, master, text, row, top):
        ctk.CTkLabel(master, text=text, font=self.font_heading, text_color=COLORS["text"],
                     anchor="w").grid(row=row, column=0, sticky="ew", padx=20, pady=(top, 8))

    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=0, height=56)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_rowconfigure(0, weight=1)
        bar.grid_columnconfigure(4, weight=1)

        ctk.CTkLabel(bar, text="High-Pass Filter", font=self.font_title,
                     text_color=COLORS["text"]).grid(row=0, column=0, padx=(20, 28))
        self.build_button = self._secondary_button(bar, "Build Release", self.start_build, width=128)
        self.build_button.grid(row=0, column=1, padx=(0, 14))

        self.build_dot = tk.Canvas(bar, width=10, height=10, bg=COLORS["panel"], highlightthickness=0)
        self.build_dot.grid(row=0, column=2, padx=(0, 8))
        self.build_status = ctk.CTkLabel(bar, text="", font=self.font, text_color=COLORS["text2"], anchor="w")
        self.build_status.grid(row=0, column=3, sticky="w")

        self.log_button = ctk.CTkButton(
            bar, text="Show log", command=self.toggle_log, font=self.font, width=92, height=34,
            corner_radius=6, fg_color="transparent", hover_color=COLORS["field_hover"],
            text_color=COLORS["text2"],
        )
        self.log_button.grid(row=0, column=4, sticky="w", padx=(10, 0))

        self.save_button = self._secondary_button(bar, "Save Output…", self.save_output, width=132)
        self.save_button.grid(row=0, column=5, padx=20)
        self.save_button.configure(state="disabled")

        self._separator(self, row=0, column=0, columnspan=2).grid_configure(sticky="sew")

    def _build_rail(self):
        rail = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=0, width=332)
        rail.grid(row=1, column=0, rowspan=2, sticky="nsew")
        rail.pack_propagate(False)

        # Run is packed first at the bottom, so it keeps its place whatever the content above needs.
        run_box = ctk.CTkFrame(rail, fg_color="transparent")
        run_box.pack(side="bottom", fill="x")
        self.run_button = ctk.CTkButton(
            run_box, text="Run", command=self.start_run, font=self.font_strong, height=44,
            corner_radius=6, fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], text_color_disabled="#6E6247",
        )
        self.run_button.pack(fill="x", padx=20, pady=(12, 20))

        content = ctk.CTkFrame(rail, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True)
        content.grid_columnconfigure(0, weight=1)

        # Image
        self._heading(content, "Image", row=0, top=18)
        image_box = ctk.CTkFrame(content, fg_color="transparent")
        image_box.grid(row=1, column=0, sticky="ew", padx=20)
        image_box.grid_columnconfigure(0, weight=1)
        self.sample_menu = ctk.CTkOptionMenu(
            image_box, values=["No samples"], command=self.pick_sample, font=self.font, height=34,
            corner_radius=6, fg_color=COLORS["field"], button_color=COLORS["field"],
            button_hover_color=COLORS["field_hover"], text_color=COLORS["text"],
            dropdown_fg_color=COLORS["field"], dropdown_hover_color=COLORS["selected"],
            dropdown_text_color=COLORS["text"], dropdown_font=self.font, dynamic_resizing=False,
        )
        self.sample_menu.grid(row=0, column=0, sticky="ew")
        self._secondary_button(image_box, "Upload Image…", self.upload_image, width=128).grid(
            row=0, column=1, padx=(8, 0))
        self.image_size = ctk.CTkLabel(image_box, text="No image selected", font=self.font_small, height=22,
                                       text_color=COLORS["text3"], anchor="w")
        self.image_size.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self._separator(content, row=2, column=0, pady=(14, 0))

        # Backend
        self._heading(content, "Backend", row=3, top=16)
        backend_box = ctk.CTkFrame(content, fg_color="transparent")
        backend_box.grid(row=4, column=0, sticky="ew", padx=20)
        backend_box.grid_columnconfigure(1, weight=1)
        self.backend_control = Segmented(backend_box, [(b.key, b.label) for b in BACKENDS],
                                         self.on_backend, self.font)
        self.backend_control.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.backend_note = ctk.CTkLabel(backend_box, text="", font=self.font_small, height=22,
                                         text_color=COLORS["text3"], anchor="w")
        self.backend_note.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 0))

        self.workers_label = ctk.CTkLabel(backend_box, text="Threads", font=self.font,
                                          text_color=COLORS["text2"], anchor="w")
        self.workers_label.grid(row=2, column=0, sticky="w", pady=(10, 0))
        stepper = ctk.CTkFrame(backend_box, fg_color="transparent")
        stepper.grid(row=2, column=2, sticky="e", pady=(10, 0))
        self.workers = tk.StringVar(value=str(min(8, os.cpu_count() or 4)))
        self.minus_button = self._secondary_button(stepper, "−", lambda: self.step_workers(-1), width=34)
        self.minus_button.grid(row=0, column=0)
        self.workers_entry = ctk.CTkEntry(
            stepper, textvariable=self.workers, width=56, height=34, justify="center",
            font=self.font_mono, corner_radius=6, fg_color=COLORS["field"],
            border_color=COLORS["border"], text_color=COLORS["text"],
        )
        self.workers_entry.grid(row=0, column=1, padx=6)
        self.plus_button = self._secondary_button(stepper, "+", lambda: self.step_workers(1), width=34)
        self.plus_button.grid(row=0, column=2)

        self.schedule_label = ctk.CTkLabel(backend_box, text="Schedule", font=self.font,
                                           text_color=COLORS["text2"], anchor="w")
        self.schedule_label.grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.schedule_menu = ctk.CTkOptionMenu(
            backend_box, values=[clause for _, clause in SCHEDULES], command=lambda _v: self.update_run_button(),
            font=self.font_mono, width=142, height=34, corner_radius=6, fg_color=COLORS["field"],
            button_color=COLORS["field"], button_hover_color=COLORS["field_hover"],
            text_color=COLORS["text"], text_color_disabled=COLORS["disabled"],
            dropdown_fg_color=COLORS["field"], dropdown_hover_color=COLORS["selected"],
            dropdown_text_color=COLORS["text"], dropdown_font=self.font_mono, dynamic_resizing=False,
        )
        self.schedule_menu.grid(row=3, column=2, sticky="e", pady=(10, 0))
        self.schedule_menu.set("static")
        self._separator(content, row=5, column=0, pady=(14, 0))

        # Kernel
        self._heading(content, "Kernel", row=6, top=16)
        kernel_box = ctk.CTkFrame(content, fg_color="transparent")
        kernel_box.grid(row=7, column=0, sticky="ew", padx=20)
        kernel_box.grid_columnconfigure(0, weight=1)
        self.kernel_control = Segmented(kernel_box, [(k, f"{k}×{k}") for k in KERNEL_SIZES],
                                        self.on_kernel, self.font_small)
        self.kernel_control.grid(row=0, column=0, sticky="ew")
        self.kernel_canvas = tk.Canvas(kernel_box, height=1, bg=COLORS["panel"], highlightthickness=0)
        self.kernel_canvas.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        self.kernel_caption = ctk.CTkLabel(kernel_box, text="", font=self.font_small, height=22,
                                           text_color=COLORS["text3"], anchor="w")
        self.kernel_caption.grid(row=2, column=0, sticky="ew", pady=(6, 0))

        self.kernel_control.set(3)
        self.after_idle(self.draw_kernel)

    def _build_viewer(self):
        viewer = ctk.CTkFrame(self, fg_color=COLORS["canvas"], corner_radius=0)
        viewer.grid(row=1, column=1, sticky="nsew")
        viewer.grid_columnconfigure(0, weight=1)
        viewer.grid_rowconfigure(1, weight=1)
        ctk.CTkFrame(viewer, width=1, fg_color=COLORS["border"], corner_radius=0).place(
            x=0, y=0, relheight=1)

        # The latest time is the headline result of the window.
        header = ctk.CTkFrame(viewer, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(14, 0))
        header.grid_columnconfigure(2, weight=1)
        self.result_time = ctk.CTkLabel(header, text="No run yet", font=self.font_result_detail,
                                        text_color=COLORS["text3"], anchor="w")
        self.result_time.grid(row=0, column=0, sticky="w")
        self.result_detail = ctk.CTkLabel(header, text="", font=self.font_result_detail,
                                          text_color=COLORS["text2"], anchor="w")
        self.result_detail.grid(row=0, column=1, sticky="w", padx=(16, 0), pady=(6, 0))
        self.view_control = Segmented(header, [("side", "Side by side"), ("wipe", "Wipe")],
                                      self.on_view, self.font_small)
        self.view_control.grid(row=0, column=3, sticky="e", ipadx=4)
        self.view_control.set("side")
        self.view_control.set_enabled("wipe", False)

        self.canvas = tk.Canvas(viewer, bg=COLORS["canvas"], highlightthickness=0, takefocus=1)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=1)
        self.canvas.bind("<Configure>", lambda _e: self.render())
        self.canvas.bind("<Button-1>", self.on_wipe_drag)
        self.canvas.bind("<B1-Motion>", self.on_wipe_drag)
        self.canvas.bind("<Left>", lambda _e: self.nudge_wipe(-0.02))
        self.canvas.bind("<Right>", lambda _e: self.nudge_wipe(0.02))

    def _build_bottom_panel(self):
        """Runs and the build log share one panel, so opening the log never shrinks the viewer."""
        panel = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=0, height=220)
        panel.grid(row=2, column=1, sticky="ew")
        panel.grid_propagate(False)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)
        self._separator(panel, row=0, column=0).grid_configure(sticky="new")

        header = ctk.CTkFrame(panel, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=(24, 20), pady=(12, 8))
        header.grid_columnconfigure(1, weight=1)
        self.panel_tabs = Segmented(header, [("runs", "Runs"), ("log", "Build and run log")],
                                    self.show_panel, self.font_small)
        self.panel_tabs.grid(row=0, column=0, sticky="w")
        self.panel_hint = ctk.CTkLabel(header, text="", font=self.font_small, text_color=COLORS["text3"],
                                       anchor="w")
        self.panel_hint.grid(row=0, column=1, sticky="w", padx=(16, 0))
        self._ghost_button(header, "Clear", self.clear_panel, width=58).grid(row=0, column=2, sticky="e")

        # Runs table
        self.runs_view = tk.Frame(panel, bg=COLORS["border"], bd=0)
        self.runs_view.grid_columnconfigure(0, weight=1)
        self.runs_view.grid_rowconfigure(0, weight=1)
        columns = ("image", "backend", "schedule", "k", "workers", "time", "speedup")
        self.table = ttk.Treeview(self.runs_view, columns=columns, show="headings", style="Runs.Treeview",
                                  selectmode="browse")
        for column, heading, width, anchor in (
            ("image", "Image", 220, "w"), ("backend", "Backend", 130, "w"), ("schedule", "Schedule", 120, "w"),
            ("k", "Kernel", 90, "e"),
            ("workers", "Workers", 90, "e"), ("time", "Time (ms)", 120, "e"), ("speedup", "Speedup", 110, "e"),
        ):
            self.table.heading(column, text=heading, anchor=anchor)
            self.table.column(column, width=width, minwidth=60, anchor=anchor, stretch=True)
        self.table.grid(row=0, column=0, sticky="nsew", padx=1, pady=1)
        self.table_empty = ctk.CTkLabel(
            self.runs_view, text="No runs yet. Each run adds its time here so backends can be compared.",
            font=self.font_small, text_color=COLORS["text3"], fg_color=COLORS["panel"], corner_radius=0,
        )
        self.table_empty.place(relx=0.5, rely=0.6, anchor="center")

        # Log
        self.log_text = ctk.CTkTextbox(
            panel, font=self.font_mono, fg_color=COLORS["canvas"], text_color=COLORS["text2"],
            border_width=1, border_color=COLORS["border"], corner_radius=6, wrap="none",
        )
        self.log_text.tag_config("error", foreground=COLORS["error"])
        self.log_text.tag_config("ok", foreground=COLORS["ok"])
        self.log_text.tag_config("step", foreground=COLORS["text"])
        self.log_text.configure(state="disabled")

        self.panel_tabs.set("runs", notify=True)

    def _build_status_bar(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=0, height=40)
        bar.grid(row=3, column=0, columnspan=2, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_rowconfigure(0, weight=1)
        bar.grid_columnconfigure(2, weight=1)
        self._separator(bar, row=0, column=0, columnspan=4).grid_configure(sticky="new")
        self.status_time = ctk.CTkLabel(bar, text="", font=self.font_time, text_color=COLORS["text"])
        self.status_time.grid(row=0, column=0, padx=(20, 12))
        self.status_info = ctk.CTkLabel(bar, text="No run yet", font=self.font, text_color=COLORS["text2"],
                                        anchor="w")
        self.status_info.grid(row=0, column=1, sticky="w")
        self.status_path = ctk.CTkLabel(bar, text="", font=self.font_small, text_color=COLORS["text3"],
                                        anchor="e")
        self.status_path.grid(row=0, column=3, sticky="e", padx=20)

    def _style_tables(self):
        scale = self._get_window_scaling()
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Runs.Treeview", background=COLORS["panel"], fieldbackground=COLORS["panel"],
                        foreground=COLORS["text"], font=(self.ui_family, 12), rowheight=int(30 * scale),
                        borderwidth=0, relief="flat")
        style.configure("Runs.Treeview.Heading", background=COLORS["field"], foreground=COLORS["text2"],
                        font=(self.ui_family, 11, "bold"), borderwidth=0, relief="flat", padding=(8, 6))
        style.map("Runs.Treeview", background=[("selected", COLORS["selected"])],
                  foreground=[("selected", COLORS["text"])])
        style.map("Runs.Treeview.Heading", background=[("active", COLORS["field_hover"])])
        style.layout("Runs.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    def _bind_shortcuts(self):
        self.bind("<Control-r>", lambda _e: self.start_run())
        self.bind("<Control-b>", lambda _e: self.start_build())
        self.bind("<Control-s>", lambda _e: self.save_output())
        self.bind("<Control-l>", lambda _e: self.toggle_log())
        self.bind("<Control-Key-1>", lambda _e: self.view_control.set("side", notify=True))
        self.bind("<Control-Key-2>", lambda _e: self.output_image is not None
                  and self.view_control.set("wipe", notify=True))

    # -- backends and images -------------------------------------------------

    def refresh_backends(self):
        self.states = {b.key: backend_state(b) for b in BACKENDS}
        self.schedules = schedules_state()
        for backend in BACKENDS:
            runnable, _ = self.states[backend.key]
            self.backend_control.set_enabled(backend.key, runnable)
        current = self.backend_control.value
        if current is None or not self.states[current][0]:
            ready = [b.key for b in BACKENDS if self.states[b.key][0]]
            self.backend_control.set(ready[0] if ready else "seq")
        self.on_backend(self.backend_control.value)
        self.update_build_summary()

    def update_build_summary(self, override=None, color=None):
        if override is not None:
            text, dot = override, color
        else:
            ready = [b for b in BACKENDS if self.states[b.key][0]]
            if not ready:
                text, dot = "Nothing built yet. Click Build Release.", COLORS["text3"]
            else:
                text = "Ready: " + ", ".join(b.label for b in ready)
                dot = COLORS["ok"]
        self.build_status.configure(text=text)
        self.build_dot.delete("all")
        self.build_dot.create_oval(1, 1, 9, 9, fill=dot, outline="")

    def on_backend(self, key):
        backend = BACKEND_BY_KEY[key]
        notes = [f"{b.label}: {self.states[b.key][1]}" for b in BACKENDS if self.states.get(b.key, (0, ""))[1]]
        if self.states.get("omp", (False, ""))[0] and self.schedules[1]:
            notes.append(f"OpenMP: {self.schedules[1]}")
        self.backend_note.configure(text="  ·  ".join(notes))
        uses_workers = bool(backend.workers_label)
        self.workers_label.configure(
            text=backend.workers_label if uses_workers else "Runs on one core",
            text_color=COLORS["text2"] if uses_workers else COLORS["text3"],
        )
        for widget in (self.minus_button, self.plus_button, self.workers_entry):
            widget.configure(state="normal" if uses_workers else "disabled")
        self.workers_entry.configure(text_color=COLORS["text"] if uses_workers else COLORS["disabled"])
        uses_schedule = key == "omp" and self.schedules[0]
        self.schedule_label.configure(text_color=COLORS["text2"] if uses_schedule else COLORS["text3"])
        self.schedule_menu.configure(state="normal" if uses_schedule else "disabled")
        self.update_run_button()

    def step_workers(self, delta):
        self.workers.set(str(max(1, min(256, self.worker_count() + delta))))

    def worker_count(self):
        try:
            return max(1, min(256, int(self.workers.get())))
        except ValueError:
            return 1

    def update_run_button(self):
        key = self.backend_control.value
        runnable = self.states.get(key, (False, ""))[0]
        if key == "omp":
            runnable = runnable and self.schedules[0]
        label = BACKEND_BY_KEY[key].label if key else ""
        if self.busy:
            self.run_button.configure(state="disabled")
            return
        self.run_button.configure(text=f"Run {label}",
                                  state="normal" if runnable and self.input_image else "disabled")

    def refresh_samples(self):
        samples = sorted(p.name for p in INPUT_DIR.glob("*") if p.suffix.lower() in IMAGE_EXTENSIONS) \
            if INPUT_DIR.exists() else []
        if samples:
            self.sample_menu.configure(values=samples, state="normal")
            self.sample_menu.set(samples[0])
            self.load_input(INPUT_DIR / samples[0])
        else:
            self.sample_menu.configure(values=["No images in data/input"], state="disabled")
            self.sample_menu.set("No images in data/input")
            self.render()

    def pick_sample(self, name):
        self.load_input(INPUT_DIR / name)

    def upload_image(self):
        path = filedialog.askopenfilename(
            title="Choose an image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All files", "*.*")],
        )
        if path:
            self.load_input(Path(path))
            self.sample_menu.set(Path(path).name)

    def load_input(self, path):
        try:
            image = Image.open(path)
            image.load()
        except (OSError, ValueError) as error:
            self.show_error(f"Cannot open {path.name}: {error}")
            return
        self.input_path = path
        self.input_image = image.convert("RGB")
        self.fit_cache.clear()
        self.clear_output()
        w, h = self.input_image.size
        self.image_size.configure(text=f"{w} × {h} px")
        self.title(f"High-Pass Filter — {path.name}")
        self.update_run_button()
        self.render()

    def clear_output(self):
        self.output_path = None
        self.output_image = None
        self.output_label = ""
        self.save_button.configure(state="disabled")
        self.view_control.set_enabled("wipe", False)
        if self.view_mode == "wipe":
            self.view_control.set("side", notify=True)

    # -- kernel preview -------------------------------------------------------

    def on_kernel(self, _size):
        self.draw_kernel()

    def draw_kernel(self):
        size = self.kernel_control.value
        canvas = self.kernel_canvas
        width = canvas.winfo_width()
        if width <= 1:
            self.after(30, self.draw_kernel)
            return
        scale = self._get_window_scaling()
        cell = min(int(40 * scale), width // size, int(176 * scale) // size)
        side = cell * size
        canvas.configure(height=side + 2)
        canvas.delete("all")
        x0 = (width - side) // 2
        font_px = max(int(9 * scale), int(cell * 0.42))
        for row, weights in enumerate(high_pass_kernel(size)):
            for col, weight in enumerate(weights):
                tone = max(0, min(255, 128 + weight * 40))
                fill = f"#{tone:02x}{tone:02x}{tone:02x}"
                text_color = "#141414" if tone >= 118 else "#F2F2F2"
                if weight == 0:
                    text_color = "#3E3E3E"
                left, top = x0 + col * cell, 1 + row * cell
                canvas.create_rectangle(left, top, left + cell - 1, top + cell - 1, fill=fill,
                                        outline=COLORS["panel"])
                canvas.create_text(left + cell / 2, top + cell / 2, text=str(weight), fill=text_color,
                                   font=(self.mono_family, -font_px))
        self.kernel_caption.configure(text=f"Center {4 * (size // 2)}, arms −1, sum 0. Shaded in output tones.")

    # -- viewer --------------------------------------------------------------

    def on_view(self, mode):
        self.view_mode = mode
        self.canvas.configure(cursor="sb_h_double_arrow" if mode == "wipe" else "")
        if mode == "wipe":
            self.canvas.focus_set()
        self.render()

    def on_wipe_drag(self, event):
        if self.view_mode != "wipe" or not self.wipe_box:
            return
        x0, width = self.wipe_box
        self.wipe = max(0.0, min(1.0, (event.x - x0) / max(1, width)))
        self.render()

    def nudge_wipe(self, delta):
        if self.view_mode == "wipe":
            self.wipe = max(0.0, min(1.0, self.wipe + delta))
            self.render()

    def fit(self, image, max_w, max_h):
        """Scales down to fit (never up, so pixels stay 1:1 when they fit); cached per size."""
        key = (id(image), max_w, max_h)
        if key not in self.fit_cache:
            if len(self.fit_cache) > 12:
                self.fit_cache.clear()
            scale = min(max_w / image.width, max_h / image.height, 1.0)
            size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
            resized = image if scale == 1.0 else image.resize(size, Image.LANCZOS)
            self.fit_cache[key] = (resized.convert("RGB"), scale)
        return self.fit_cache[key]

    def _caption(self, x, y, text, anchor="sw"):
        self.canvas.create_text(x, y, text=text, anchor=anchor, fill=COLORS["text2"],
                                font=(self.ui_family, -int(14 * self._get_window_scaling())))

    def render(self):
        canvas = self.canvas
        canvas.delete("all")
        self.wipe_box = None
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        if cw < 20 or ch < 20:
            return
        s = self._get_window_scaling()
        pad, caption_gap = int(24 * s), int(30 * s)

        if self.input_image is None:
            canvas.create_text(cw / 2, ch / 2 - 12 * s, text="Choose an image to start",
                               fill=COLORS["text"], font=(self.ui_family, -int(18 * s), "bold"))
            canvas.create_text(cw / 2, ch / 2 + 16 * s,
                               text="Use Upload Image… or put a JPG, PNG or BMP in data/input.",
                               fill=COLORS["text3"], font=(self.ui_family, -int(14 * s)))
            return

        name = self.input_path.name
        avail_h = ch - caption_gap - pad

        if self.view_mode == "wipe" and self.output_image is not None:
            left_img, scale = self.fit(self.input_image, cw - 2 * pad, avail_h)
            right_img, _ = self.fit(self.output_image, cw - 2 * pad, avail_h)
            w, h = left_img.size
            split = int(w * self.wipe)
            composite = right_img.copy()
            composite.paste(left_img.crop((0, 0, split, h)), (0, 0))
            x0 = (cw - w) // 2
            y0 = caption_gap + (avail_h - h) // 2
            self.photo = ImageTk.PhotoImage(composite)
            canvas.create_image(x0, y0, image=self.photo, anchor="nw")
            canvas.create_rectangle(x0 - 1, y0 - 1, x0 + w, y0 + h, outline=COLORS["border"])
            self._caption(x0, y0 - 8 * s, f"{name}  ·  {scale:.0%}")
            self._caption(x0 + w, y0 - 8 * s, self.output_label, anchor="se")
            line_x = x0 + split
            canvas.create_line(line_x, y0, line_x, y0 + h, fill=COLORS["accent"], width=max(2, int(2 * s)))
            r = int(9 * s)
            cy = y0 + h / 2
            canvas.create_oval(line_x - r, cy - r, line_x + r, cy + r, fill=COLORS["accent"], outline="")
            for dx in (-3 * s, 3 * s):
                canvas.create_line(line_x + dx, cy - 4 * s, line_x + dx, cy + 4 * s,
                                   fill=COLORS["on_accent"], width=max(1, int(1.5 * s)))
            self.wipe_box = (x0, w)
            return

        if self.output_image is None:
            hint_gap = int(34 * s)
            img, scale = self.fit(self.input_image, cw - 2 * pad, avail_h - hint_gap)
            x0 = (cw - img.width) // 2
            y0 = caption_gap + (avail_h - hint_gap - img.height) // 2
            self.photo = ImageTk.PhotoImage(img)
            canvas.create_image(x0, y0, image=self.photo, anchor="nw")
            canvas.create_rectangle(x0 - 1, y0 - 1, x0 + img.width, y0 + img.height, outline=COLORS["border"])
            self._caption(x0, y0 - 8 * s, f"{name}  ·  {scale:.0%}")
            canvas.create_text(cw / 2, y0 + img.height + 22 * s,
                               text="Run the filter to see the high-pass result next to it.",
                               fill=COLORS["text3"], font=(self.ui_family, -int(14 * s)))
            return

        gap = int(16 * s)
        slot_w = (cw - 2 * pad - gap) // 2
        left_img, scale = self.fit(self.input_image, slot_w, avail_h)
        right_img, _ = self.fit(self.output_image, slot_w, avail_h)
        y0 = caption_gap + (avail_h - left_img.height) // 2
        total_w = left_img.width + gap + right_img.width
        x_left = (cw - total_w) // 2
        x_right = x_left + left_img.width + gap
        pair = Image.new("RGB", (total_w, left_img.height), COLORS["canvas"])
        pair.paste(left_img, (0, 0))
        pair.paste(right_img, (left_img.width + gap, 0))
        self.photo = ImageTk.PhotoImage(pair)
        canvas.create_image(x_left, y0, image=self.photo, anchor="nw")
        for x, img in ((x_left, left_img), (x_right, right_img)):
            canvas.create_rectangle(x - 1, y0 - 1, x + img.width, y0 + img.height, outline=COLORS["border"])
        self._caption(x_left, y0 - 8 * s, f"{name}  ·  {scale:.0%}")
        self._caption(x_right, y0 - 8 * s, self.output_label)

    # -- build ---------------------------------------------------------------

    def set_busy(self, busy):
        self.busy = busy
        self.build_button.configure(state="disabled" if busy else "normal")
        self.update_run_button()

    def start_build(self):
        if self.busy:
            return
        self.set_busy(True)
        self.update_build_summary("Configuring…", COLORS["accent"])
        self.log_line("== Build Release", "step")
        threading.Thread(target=self._build_worker, daemon=True).start()

    def _stream(self, command):
        shown = " ".join(f'"{c}"' if " " in str(c) else str(c) for c in command)
        self.events.put(("log", "> " + short_paths(shown), "step"))
        process = subprocess.Popen(
            [str(c) for c in command], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
        for line in process.stdout:
            line = short_paths(line.rstrip())
            tag = "error" if re.search(r"\berror [A-Z]{1,4}\d+|: (fatal )?error\b", line, re.IGNORECASE) else None
            self.events.put(("log", line, tag))
        return process.wait()

    def _build_worker(self):
        cmake = find_cmake()
        if cmake is None:
            self.events.put(("build_done", {}, "CMake not found. Install Visual Studio with C++ tools."))
            return
        try:
            if self._stream([cmake, "-S", ROOT, "-B", BUILD_DIR, "-DCMAKE_BUILD_TYPE=Release"]) != 0:
                self.events.put(("build_done", {}, "Configure failed. See the log."))
                return
            results = {}
            for backend in BACKENDS:
                if not has_main(backend):
                    results[backend.key] = "not implemented"
                    self.events.put(("log", f"-- {backend.label}: skipped, no main() yet", "step"))
                    continue
                if not (BUILD_DIR / f"{backend.target}.vcxproj").exists() and \
                        not (BUILD_DIR / "build.ninja").exists():
                    results[backend.key] = "MS-MPI not installed" if backend.key == "mpi" else "no target"
                    self.events.put(("log", f"-- {backend.label}: no build target ({results[backend.key]})", "step"))
                    continue
                self.events.put(("status", f"Building {backend.label}…"))
                code = self._stream([cmake, "--build", BUILD_DIR, "--config", "Release", "--target", backend.target])
                results[backend.key] = "ok" if code == 0 else "failed"
                self.events.put(("log", f"-- {backend.label}: {'built' if code == 0 else 'FAILED'}",
                                 "ok" if code == 0 else "error"))
                if backend.key == "omp" and code == 0:
                    self.events.put(("status", "Building OpenMP schedules…"))
                    code = self._stream([cmake, "--build", BUILD_DIR, "--config", "Release",
                                         "--target", *SCHEDULE_TARGETS])
                    results["omp_schedules"] = "ok" if code == 0 else "failed"
                    self.events.put(("log", f"-- OpenMP schedules: {'built' if code == 0 else 'FAILED'}",
                                     "ok" if code == 0 else "error"))
            self.events.put(("build_done", results, None))
        except OSError as error:
            self.events.put(("build_done", {}, f"Build could not start: {error}"))

    def finish_build(self, results, error):
        self.set_busy(False)
        self.refresh_backends()
        if error:
            self.update_build_summary(error, COLORS["error"])
            self.open_log()
            return
        failed = [BACKEND_BY_KEY[k].label if k in BACKEND_BY_KEY else "OpenMP schedules"
                  for k, v in results.items() if v == "failed"]
        if failed:
            self.update_build_summary("Build failed: " + ", ".join(failed) + ". See the log.", COLORS["error"])
            self.open_log()

    # -- run -----------------------------------------------------------------

    def start_run(self):
        backend = BACKEND_BY_KEY[self.backend_control.value]
        if self.busy or self.input_path is None or not self.states[backend.key][0]:
            return
        size = self.kernel_control.value
        workers = self.worker_count() if backend.workers_label else 1
        if backend.workers_label:
            self.workers.set(str(workers))
        schedule = self.schedule_menu.get() if backend.key == "omp" else ""
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        suffix = f"_n{workers}" if backend.workers_label else ""
        name = backend.key + (f"_{SCHEDULE_KEY_BY_CLAUSE[schedule]}" if schedule else "")
        output = OUTPUT_DIR / f"{self.input_path.stem}_{name}_k{size}{suffix}.png"
        exe = BIN_DIR / f"{backend.target}.exe"
        if backend.key == "seq":
            command = [exe, self.input_path, output, size]
        elif backend.key == "omp":
            command = [schedule_exe(SCHEDULE_KEY_BY_CLAUSE[schedule]), self.input_path, output, size, workers]
        else:
            command = [find_mpiexec(), "-n", workers, exe, self.input_path, output, size]
        self.set_busy(True)
        self.run_button.configure(text="Running…")
        self.status_info.configure(text=f"Running {backend.label}, {size}×{size}…", text_color=COLORS["text2"])
        run = {"backend": backend, "k": size, "workers": workers, "output": output,
               "image": str(self.input_path), "schedule": schedule}
        threading.Thread(target=self._run_worker, args=(command, run), daemon=True).start()

    def _run_worker(self, command, run):
        self.events.put(("log", "> " + short_paths(" ".join(str(c) for c in command)), "step"))
        try:
            result = subprocess.run([str(c) for c in command], cwd=ROOT, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=600, creationflags=NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.events.put(("run_done", run, None, f"Could not run: {error}"))
            return
        output = (result.stdout + result.stderr).strip()
        for line in output.splitlines():
            self.events.put(("log", short_paths(line), "error" if result.returncode else None))
        if result.returncode != 0:
            last = output.splitlines()[-1] if output else f"exit code {result.returncode}"
            self.events.put(("run_done", run, None, short_paths(last)))
            return
        self.events.put(("run_done", run, parse_time_ms(output), None))

    def speedup_text(self, entry):
        if entry["backend"].key == "seq":
            return "baseline"
        base = next((r["time"] for r in reversed(self.history)
                     if r["backend"].key == "seq" and r["k"] == entry["k"] and r["image"] == entry["image"]), None)
        return f"{base / entry['time']:.2f}×" if base else "—"

    def finish_run(self, run, time_ms, error):
        self.set_busy(False)
        backend = run["backend"]
        if error:
            self.show_error(f"{backend.label} failed: {error}")
            return
        try:
            image = Image.open(run["output"])
            image.load()
        except OSError as open_error:
            self.show_error(f"Output missing: {open_error}")
            return
        self.output_path = run["output"]
        self.output_image = image
        self.fit_cache.clear()
        kernel = f"{run['k']}×{run['k']}"
        workers = f"{run['workers']} {backend.workers_label.lower()}" if backend.workers_label else ""
        schedule = f"schedule({run['schedule']})" if run["schedule"] else ""
        self.output_label = "  ·  ".join(p for p in ("High-pass", backend.label, kernel, workers, schedule) if p)
        self.save_button.configure(state="normal")
        self.view_control.set_enabled("wipe", True)

        w, h = image.size
        if time_ms is not None:
            run["time"] = time_ms
            self.add_history(run)
            speedup = self.speedup_text(run)
            detail_parts = [backend.label, kernel, workers, schedule,
                            "baseline" if speedup == "baseline" else f"speedup {speedup}"]
            self.result_time.configure(text=f"{time_ms:.2f} ms", font=self.font_result, text_color=COLORS["text"])
            self.result_detail.configure(text="  ·  ".join(p for p in detail_parts if p))
            self.status_time.configure(text=f"{time_ms:.2f} ms", text_color=COLORS["text"])
            self.title(f"High-Pass Filter — {self.input_path.name} · {backend.label} · {time_ms:.2f} ms")
        else:
            self.result_time.configure(text="No time printed", font=self.font_result_detail,
                                       text_color=COLORS["text3"])
            self.result_detail.configure(text="")
            self.status_time.configure(text="")
        info = f"{w} × {h} px   ·   {backend.label}   ·   {kernel}"
        if workers:
            info += f"   ·   {workers}"
        if schedule:
            info += f"   ·   {schedule}"
        self.status_info.configure(text=info, text_color=COLORS["text2"])
        self.status_path.configure(text=str(self.output_path.relative_to(ROOT)))
        self.render()

    def add_history(self, run):
        self.history.append(run)
        self.table_empty.place_forget()
        self.table.delete(*self.table.get_children())
        for entry in reversed(self.history):
            workers = entry["workers"] if entry["backend"].workers_label else 1
            self.table.insert("", "end", values=(Path(entry["image"]).name, entry["backend"].label,
                                                 entry["schedule"] or "—", f"{entry['k']}×{entry['k']}", workers,
                                                 f"{entry['time']:.2f}", self.speedup_text(entry)))

    def save_output(self):
        if self.output_path is None:
            return
        target = filedialog.asksaveasfilename(
            title="Save output", initialfile=self.output_path.name, defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg"), ("BMP", "*.bmp")],
        )
        if not target:
            return
        try:
            Image.open(self.output_path).save(target)
            self.status_path.configure(text=f"Saved to {target}")
        except (OSError, ValueError) as error:
            self.show_error(f"Could not save: {error}")

    # -- bottom panel, log and events -----------------------------------------

    def show_panel(self, which):
        if which == "log":
            self.runs_view.grid_remove()
            self.log_text.grid(row=1, column=0, sticky="nsew", padx=(24, 20), pady=(0, 14))
            self.panel_hint.configure(text="Compiler and program output")
            self.log_button.configure(text="Hide log")
        else:
            self.log_text.grid_remove()
            self.runs_view.grid(row=1, column=0, sticky="nsew", padx=(24, 20), pady=(0, 14))
            self.panel_hint.configure(text="Speedup = Sequential time ÷ this time, same image and kernel")
            self.log_button.configure(text="Show log")

    def clear_panel(self):
        if self.panel_tabs.value == "log":
            self.log_text.configure(state="normal")
            self.log_text.delete("1.0", "end")
            self.log_text.configure(state="disabled")
        else:
            self.history.clear()
            self.table.delete(*self.table.get_children())
            self.table_empty.place(relx=0.5, rely=0.6, anchor="center")

    def show_error(self, message):
        self.status_time.configure(text="Error", text_color=COLORS["error"])
        self.status_info.configure(text=message, text_color=COLORS["error"])
        self.log_line(message, "error")
        self.open_log()

    def log_line(self, text, tag=None):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n", tag or ())
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def open_log(self):
        self.panel_tabs.set("log", notify=True)

    def toggle_log(self):
        self.panel_tabs.set("runs" if self.panel_tabs.value == "log" else "log", notify=True)

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "log":
                    self.log_line(event[1], event[2])
                elif kind == "status":
                    self.update_build_summary(event[1], COLORS["accent"])
                elif kind == "build_done":
                    self.finish_build(event[1], event[2])
                elif kind == "run_done":
                    self.finish_run(event[1], event[2], event[3])
        except queue.Empty:
            pass
        self.poll_id = self.after(50, self._poll_events)


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    App().mainloop()
