import ctypes
from ctypes import wintypes
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
from tkinter import ttk, messagebox

from nexa_browser import NexaBrowser, NexaAutomationError


# ==============================================================================
# DEFAULT CONFIGURATION (Pre-fill your inputs here; editable in GUI as well)
# ==============================================================================
DEFAULT_CONFIG = {
    "target_url": "https://limited.facebook.com/login/identify/",
    "user_agents": [
        "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/159.0.8154.74 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/590.0.0.3.111;IABMV/1;]",  # UA 1
        "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/158.0.8127.92 Mobile Safari/537.36[FBAN/EMA;FBLC/en_US;FBAV/541.0.0.4.111;FBCX/modulariab;]",  # UA 2
        "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/158.0.8127.92 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/589.0.0.118.98;]",  # UA 3
    ],
    "selected_ua_index": 0,       # 0 = UA 1, 1 = UA 2, 2 = UA 3
    "profile_number": 10,
    "run_mode": "single",         # "single" or "parallel"
    "max_parallel": 3,
    "action_min_ms": 400,
    "action_max_ms": 1500,
    "fresh_number": False,        # True = ON, False = OFF
    "repeat_enabled": True,       # True = ON, False = OFF
    "repeat_count": 3,
}
# ==============================================================================


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class WindowCascadeManager:
    """Positions NexaBrowser profile windows in 3 vertical columns with downward cascade."""

    SPI_GETWORKAREA = 0x0030
    SW_RESTORE = 9
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010

    def __init__(self, columns: int = 3):
        self.columns = max(1, columns)
        self.user32 = getattr(ctypes, "windll", None)
        self.user32 = self.user32.user32 if self.user32 else None

    def get_work_area(self) -> tuple[int, int, int, int]:
        if self.user32:
            rect = _RECT()
            if self.user32.SystemParametersInfoW(self.SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
            width = self.user32.GetSystemMetrics(0)
            height = max(600, self.user32.GetSystemMetrics(1) - 48)
            return 0, 0, width, height
        return 0, 0, 1920, 1040

    def get_visible_windows(self) -> dict[int, str]:
        if not self.user32:
            return {}

        result: dict[int, str] = {}
        enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _callback(hwnd, _lparam):
            if self.user32.IsWindowVisible(hwnd):
                length = self.user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    self.user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.strip()
                    if title:
                        result[int(hwnd)] = title
            return True

        self.user32.EnumWindows(enum_proc_type(_callback), 0)
        return result

    def find_new_window_hwnd(
        self,
        before_hwnds: set[int],
        profile_name: str,
        ignore_hwnd: int | None = None,
        timeout: float = 8.0,
    ) -> int | None:
        if not self.user32:
            return None

        name_lower = profile_name.casefold()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            current = self.get_visible_windows()
            new_items = [
                (hwnd, title)
                for hwnd, title in current.items()
                if hwnd not in before_hwnds and hwnd != ignore_hwnd
            ]

            for hwnd, title in new_items:
                if name_lower and name_lower in title.casefold():
                    return hwnd
            for hwnd, title in new_items:
                if "nexa" in title.casefold():
                    return hwnd
            if new_items:
                return new_items[0][0]

            time.sleep(0.15)
        return None

    def compute_slot_rect(self, task_index: int) -> tuple[int, int, int, int]:
        """Calculate (x, y, width, height) for a 1-based task_index in 3 cascaded columns."""
        work_x, work_y, work_w, work_h = self.get_work_area()
        col = (task_index - 1) % self.columns
        row_in_col = (task_index - 1) // self.columns

        col_w = work_w // self.columns
        margin_x = 8
        margin_y = 8

        cascade_x = 18 if col_w >= 500 else 12
        cascade_y = 38 if work_h >= 800 else 32

        win_w = max(340, col_w - (cascade_x * 3) - (margin_x * 2))
        win_h = max(440, int(work_h * 0.64))

        max_x_steps = max(1, (col_w - win_w - (margin_x * 2)) // cascade_x + 1)
        max_y_steps = max(1, (work_h - win_h - (margin_y * 2)) // cascade_y + 1)
        max_stack = max(1, min(max_x_steps, max_y_steps))

        stack_pos = row_in_col % max_stack
        x = work_x + (col * col_w) + margin_x + (stack_pos * cascade_x)
        y = work_y + margin_y + (stack_pos * cascade_y)
        return x, y, win_w, win_h

    def place_window(self, hwnd: int, task_index: int) -> tuple[int, int, int, int] | None:
        if not self.user32 or not hwnd:
            return None

        x, y, win_w, win_h = self.compute_slot_rect(task_index)
        self.user32.ShowWindow(hwnd, self.SW_RESTORE)
        self.user32.SetWindowPos(
            hwnd,
            0,
            x,
            y,
            win_w,
            win_h,
            self.SWP_NOZORDER | self.SWP_NOACTIVATE,
        )
        return x, y, win_w, win_h


class NexaRunnerGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NexaBrowser Profile Runner")
        self.root.resizable(False, False)

        self.is_running = False
        self.run_started_at: float | None = None
        self.stop_event = threading.Event()
        self.profile_lock = threading.Lock()
        self.ua_lock = threading.Lock()
        self.number_lock = threading.Lock()
        self.stats_lock = threading.Lock()
        self.cascade_mgr = WindowCascadeManager(columns=3)

        self.stats = {
            "running": 0,
            "completed": 0,
            "total": int(DEFAULT_CONFIG.get("profile_number", 10)),
            "errors": 0,
            "n_left": 0,
            "u_used": 0,
            "moved_del": 0,
            "b34_hit": 0,
        }

        self.saved_ua_names = self._load_saved_ua_names()
        self.stats["n_left"] = self._count_n_numbers_safe()
        self._build_ui()
        self._refresh_report_ui()

        # Compact auto-fit height so everything stays small and nothing is cut off
        self.root.update_idletasks()
        self.root.geometry(f"470x{self.root.winfo_reqheight()}")

    def _load_saved_ua_names(self) -> list[str]:
        try:
            browser = NexaBrowser()
            items = browser.user_agent.list() or []
            return [item["name"] for item in items if item.get("name")]
        except Exception:
            return []

    def _count_n_numbers_safe(self) -> int:
        try:
            browser = NexaBrowser()
            entries = browser.numbers.list() or []
            return sum(
                1
                for item in entries
                if str(item.get("status", "")).strip().upper() == "N"
                and str(item.get("value", "")).strip()
            )
        except Exception:
            return 0

    def _build_ui(self):
        pad = {"padx": 6, "pady": 2}

        main_frame = ttk.Frame(self.root, padding=(10, 6))
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Row 0: Target URL
        ttk.Label(main_frame, text="Target URL:").grid(row=0, column=0, sticky="w", **pad)
        self.url_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("target_url", "")))
        self.url_entry = ttk.Entry(main_frame, textvariable=self.url_var, width=40)
        self.url_entry.grid(row=0, column=1, columnspan=2, sticky="ew", **pad)

        # Rows 1-3: 3 Compact User Agent Slots
        default_uas = list(DEFAULT_CONFIG.get("user_agents", ["", "", ""]))
        while len(default_uas) < 3:
            default_uas.append("")

        selected_ua = int(DEFAULT_CONFIG.get("selected_ua_index", 0))
        if selected_ua not in (0, 1, 2):
            selected_ua = 0

        self.selected_ua_var = tk.IntVar(value=selected_ua)
        self.ua_vars: list[tk.StringVar] = []
        self.ua_combos: list[ttk.Combobox] = []
        self.ua_rbs: list[ttk.Radiobutton] = []

        for idx in range(3):
            rb = ttk.Radiobutton(
                main_frame,
                text=f"UA {idx + 1}:",
                variable=self.selected_ua_var,
                value=idx,
            )
            rb.grid(row=1 + idx, column=0, sticky="w", **pad)

            ua_var = tk.StringVar(value=str(default_uas[idx]))
            combo = ttk.Combobox(
                main_frame,
                textvariable=ua_var,
                values=self.saved_ua_names,
                width=38,
            )
            combo.grid(row=1 + idx, column=1, columnspan=2, sticky="ew", **pad)

            self.ua_rbs.append(rb)
            self.ua_vars.append(ua_var)
            self.ua_combos.append(combo)

        # Row 4: Profile Number
        ttk.Label(main_frame, text="Profile Number:").grid(row=4, column=0, sticky="w", **pad)
        self.profile_count_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("profile_number", 10)))
        self.profile_count_entry = ttk.Entry(main_frame, textvariable=self.profile_count_var, width=10)
        self.profile_count_entry.grid(row=4, column=1, sticky="w", **pad)

        # Row 5: Run Mode + Max Parallel inline
        ttk.Label(main_frame, text="Run Mode:").grid(row=5, column=0, sticky="w", **pad)
        default_mode = str(DEFAULT_CONFIG.get("run_mode", "single")).lower()
        if default_mode not in ("single", "parallel"):
            default_mode = "single"
        self.mode_var = tk.StringVar(value=default_mode)

        mode_frame = ttk.Frame(main_frame)
        mode_frame.grid(row=5, column=1, columnspan=2, sticky="w", **pad)

        self.single_rb = ttk.Radiobutton(
            mode_frame,
            text="Single",
            variable=self.mode_var,
            value="single",
            command=self._toggle_parallel_input,
        )
        self.single_rb.pack(side=tk.LEFT, padx=(0, 8))

        self.parallel_rb = ttk.Radiobutton(
            mode_frame,
            text="Parallel",
            variable=self.mode_var,
            value="parallel",
            command=self._toggle_parallel_input,
        )
        self.parallel_rb.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(mode_frame, text="Max:").pack(side=tk.LEFT, padx=(0, 3))
        self.max_parallel_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("max_parallel", 3)))
        self.max_parallel_entry = ttk.Entry(mode_frame, textvariable=self.max_parallel_var, width=5)
        self.max_parallel_entry.pack(side=tk.LEFT)

        # Row 6: Action Time Range (ms)
        ttk.Label(main_frame, text="Action Time (ms):").grid(row=6, column=0, sticky="w", **pad)
        action_frame = ttk.Frame(main_frame)
        action_frame.grid(row=6, column=1, columnspan=2, sticky="w", **pad)

        self.action_min_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("action_min_ms", 400)))
        self.action_min_entry = ttk.Entry(action_frame, textvariable=self.action_min_var, width=7)
        self.action_min_entry.pack(side=tk.LEFT)

        ttk.Label(action_frame, text=" to ").pack(side=tk.LEFT, padx=2)

        self.action_max_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("action_max_ms", 1500)))
        self.action_max_entry = ttk.Entry(action_frame, textvariable=self.action_max_var, width=7)
        self.action_max_entry.pack(side=tk.LEFT)

        # Row 7: Fresh Number Toggle
        ttk.Label(main_frame, text="Fresh Number:").grid(row=7, column=0, sticky="w", **pad)
        self.fresh_number_var = tk.BooleanVar(value=bool(DEFAULT_CONFIG.get("fresh_number", False)))

        fresh_frame = ttk.Frame(main_frame)
        fresh_frame.grid(row=7, column=1, columnspan=2, sticky="w", **pad)

        self.fresh_off_rb = ttk.Radiobutton(
            fresh_frame, text="OFF", variable=self.fresh_number_var, value=False
        )
        self.fresh_off_rb.pack(side=tk.LEFT, padx=(0, 10))

        self.fresh_on_rb = ttk.Radiobutton(
            fresh_frame, text="ON", variable=self.fresh_number_var, value=True
        )
        self.fresh_on_rb.pack(side=tk.LEFT)

        # Row 8: Repeat Count + ON/OFF Toggle
        ttk.Label(main_frame, text="Repeat:").grid(row=8, column=0, sticky="w", **pad)
        repeat_frame = ttk.Frame(main_frame)
        repeat_frame.grid(row=8, column=1, columnspan=2, sticky="w", **pad)

        self.repeat_count_var = tk.StringVar(value=str(DEFAULT_CONFIG.get("repeat_count", 3)))
        self.repeat_count_entry = ttk.Entry(repeat_frame, textvariable=self.repeat_count_var, width=5)
        self.repeat_count_entry.pack(side=tk.LEFT, padx=(0, 10))

        self.repeat_enabled_var = tk.BooleanVar(value=bool(DEFAULT_CONFIG.get("repeat_enabled", True)))
        self.repeat_off_rb = ttk.Radiobutton(
            repeat_frame,
            text="OFF",
            variable=self.repeat_enabled_var,
            value=False,
            command=self._toggle_repeat_input,
        )
        self.repeat_off_rb.pack(side=tk.LEFT, padx=(0, 8))

        self.repeat_on_rb = ttk.Radiobutton(
            repeat_frame,
            text="ON",
            variable=self.repeat_enabled_var,
            value=True,
            command=self._toggle_repeat_input,
        )
        self.repeat_on_rb.pack(side=tk.LEFT)

        # Row 9: Action Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=9, column=0, columnspan=3, pady=(6, 4))

        self.start_btn = ttk.Button(btn_frame, text="Start", width=14, command=self.start_run)
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.stop_btn = ttk.Button(btn_frame, text="Stop", width=14, command=self.stop_run, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=6)

        # Row 10: Compact 2-Row Live Report
        report_frame = ttk.LabelFrame(main_frame, text="Live Report", padding=(6, 4))
        report_frame.grid(row=10, column=0, columnspan=3, sticky="ew", padx=4, pady=(2, 2))

        self.lbl_running = tk.Label(report_frame, text="Running: 0", bg="#E3F2FD", padx=6, pady=2)
        self.lbl_completed = tk.Label(report_frame, text="Done: 0/10", bg="#E8F5E9", padx=6, pady=2)
        self.lbl_errors = tk.Label(report_frame, text="Err: 0", bg="#FFEBEE", padx=6, pady=2)
        self.lbl_elapsed = tk.Label(report_frame, text="Time: 00:00", bg="#F5F5F5", padx=6, pady=2)

        self.lbl_n_left = tk.Label(report_frame, text="N Left: 0", bg="#F5F5F5", padx=6, pady=2)
        self.lbl_u_used = tk.Label(report_frame, text="U Used: 0", bg="#F5F5F5", padx=6, pady=2)
        self.lbl_moved = tk.Label(report_frame, text="Moved: 0", bg="#FFF8E1", padx=6, pady=2)
        self.lbl_b34 = tk.Label(report_frame, text="B3/B4: 0", bg="#E8F5E9", padx=6, pady=2)

        row1 = (self.lbl_running, self.lbl_completed, self.lbl_errors, self.lbl_elapsed)
        row2 = (self.lbl_n_left, self.lbl_u_used, self.lbl_moved, self.lbl_b34)

        for col_idx, lbl in enumerate(row1):
            lbl.grid(row=0, column=col_idx, sticky="ew", padx=2, pady=2)
            report_frame.columnconfigure(col_idx, weight=1)
        for col_idx, lbl in enumerate(row2):
            lbl.grid(row=1, column=col_idx, sticky="ew", padx=2, pady=2)

        main_frame.columnconfigure(1, weight=1)
        self._toggle_parallel_input()
        self._toggle_repeat_input()

    def _toggle_parallel_input(self):
        if self.mode_var.get() == "parallel":
            self.max_parallel_entry.config(state=tk.NORMAL)
        else:
            self.max_parallel_entry.config(state=tk.DISABLED)

    def _toggle_repeat_input(self):
        if self.repeat_enabled_var.get():
            self.repeat_count_entry.config(state=tk.NORMAL)
        else:
            self.repeat_count_entry.config(state=tk.DISABLED)

    def _update_stat(self, **deltas: int):
        with self.stats_lock:
            for key, delta in deltas.items():
                if key in self.stats:
                    self.stats[key] += delta
        self._refresh_report_ui()

    def _set_stat(self, **values: int):
        with self.stats_lock:
            for key, val in values.items():
                if key in self.stats:
                    self.stats[key] = val
        self._refresh_report_ui()

    def _format_elapsed(self) -> str:
        if self.run_started_at is None:
            return "00:00"
        total_sec = max(0, int(time.monotonic() - self.run_started_at))
        mins, secs = divmod(total_sec, 60)
        return f"{mins:02d}:{secs:02d}"

    def _refresh_report_ui(self):
        def _apply():
            with self.stats_lock:
                snap = dict(self.stats)
            self.lbl_running.config(text=f"Running: {snap['running']}")
            self.lbl_completed.config(text=f"Done: {snap['completed']}/{snap['total']}")
            self.lbl_errors.config(text=f"Err: {snap['errors']}")
            self.lbl_elapsed.config(text=f"Time: {self._format_elapsed()}")
            self.lbl_n_left.config(text=f"N Left: {snap['n_left']}")
            self.lbl_u_used.config(text=f"U Used: {snap['u_used']}")
            self.lbl_moved.config(text=f"Moved: {snap['moved_del']}")
            self.lbl_b34.config(text=f"B3/B4: {snap['b34_hit']}")

        self.root.after(0, _apply)

    def _tick_elapsed(self):
        if self.is_running:
            self._refresh_report_ui()
            self.root.after(1000, self._tick_elapsed)

    def log(self, message: str):
        print(message, flush=True)

    def _set_controls_state(self, running: bool):
        def _update():
            state = tk.DISABLED if running else tk.NORMAL
            self.url_entry.config(state=state)
            for rb, combo in zip(self.ua_rbs, self.ua_combos):
                rb.config(state=state)
                combo.config(state=state)
            self.profile_count_entry.config(state=state)
            self.single_rb.config(state=state)
            self.parallel_rb.config(state=state)
            self.action_min_entry.config(state=state)
            self.action_max_entry.config(state=state)
            self.fresh_off_rb.config(state=state)
            self.fresh_on_rb.config(state=state)
            self.repeat_off_rb.config(state=state)
            self.repeat_on_rb.config(state=state)
            self.start_btn.config(state=state)
            self.stop_btn.config(state=tk.NORMAL if running else tk.DISABLED)
            if not running:
                self._toggle_parallel_input()
                self._toggle_repeat_input()
            else:
                self.max_parallel_entry.config(state=tk.DISABLED)
                self.repeat_count_entry.config(state=tk.DISABLED)

        self.root.after(0, _update)

    def _normalize_url(self, raw_url: str) -> str:
        url = raw_url.strip()
        if url and not url.startswith(("http://", "https://")):
            url = "https://" + url
        return url

    def start_run(self):
        if self.is_running:
            return

        url = self._normalize_url(self.url_var.get())
        if not url:
            messagebox.showerror("Invalid Input", "Please enter a target URL.")
            return

        selected_ua_idx = self.selected_ua_var.get()
        ua_input = self.ua_vars[selected_ua_idx].get().strip()

        try:
            total_profiles = int(self.profile_count_var.get().strip())
            if total_profiles < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Input", "Profile Number must be a positive integer.")
            return

        mode = self.mode_var.get()
        if mode == "parallel":
            try:
                max_workers = int(self.max_parallel_var.get().strip())
                if max_workers < 1:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Input", "Max Parallel must be a positive integer.")
                return
        else:
            max_workers = 1

        try:
            action_min_ms = int(self.action_min_var.get().strip())
            action_max_ms = int(self.action_max_var.get().strip())
            if action_min_ms < 0 or action_max_ms < action_min_ms:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Input",
                "Action Time must be valid integers (min >= 0 and max >= min).",
            )
            return

        fresh_number_enabled = bool(self.fresh_number_var.get())
        repeat_enabled = bool(self.repeat_enabled_var.get())
        repeat_count = 0
        if repeat_enabled:
            try:
                repeat_count = int(self.repeat_count_var.get().strip())
                if repeat_count < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Input", "Repeat count must be a non-negative integer.")
                return

        self.is_running = True
        self.run_started_at = time.monotonic()
        self.stop_event.clear()
        self._set_stat(
            running=0,
            completed=0,
            total=total_profiles,
            errors=0,
            n_left=self._count_n_numbers_safe(),
            u_used=0,
            moved_del=0,
            b34_hit=0,
        )
        self._set_controls_state(True)
        self._tick_elapsed()

        self.log(
            f"--- Started ({mode.upper()} | Profiles: {total_profiles} | Max Workers: {max_workers} | "
            f"UA {selected_ua_idx + 1}: {ua_input or 'Default'} | "
            f"Action: {action_min_ms}-{action_max_ms}ms | "
            f"Fresh: {'ON' if fresh_number_enabled else 'OFF'} | "
            f"Repeat: {'ON (' + str(repeat_count) + ')' if repeat_enabled else 'OFF'}) ---"
        )
        threading.Thread(
            target=self._run_manager,
            args=(
                url,
                ua_input,
                total_profiles,
                max_workers,
                action_min_ms,
                action_max_ms,
                fresh_number_enabled,
                repeat_enabled,
                repeat_count,
            ),
            daemon=True,
        ).start()

    def stop_run(self):
        if self.is_running:
            self.stop_event.set()
            self.log("Stop requested. Waiting for active tasks to finish...")

    def _create_unique_profile_and_cascade(
        self, browser: NexaBrowser, task_index: int
    ) -> tuple[dict, tuple[int, int, int, int] | None]:
        """Create a profile under lock and immediately position its window in 3-column cascade."""
        with self.profile_lock:
            before_hwnds = set(self.cascade_mgr.get_visible_windows().keys())
            gui_hwnd = None
            try:
                gui_hwnd = int(self.root.winfo_id())
            except Exception:
                pass

            existing = {item.get("name", "").casefold() for item in browser.profiles.list()}
            number = len(existing) + 1
            name = f"Profile {number}"
            while name.casefold() in existing:
                number += 1
                name = f"Profile {number}"

            created = browser.profiles.create(name=name, open=True)
            window_id = created.get("window_id")

            placed_rect = None
            hwnd = self.cascade_mgr.find_new_window_hwnd(
                before_hwnds=before_hwnds,
                profile_name=name,
                ignore_hwnd=gui_hwnd,
            )
            if hwnd:
                placed_rect = self.cascade_mgr.place_window(hwnd, task_index)
            elif window_id:
                _, _, win_w, win_h = self.cascade_mgr.compute_slot_rect(task_index)
                try:
                    client = browser.for_window(window_id)
                    client.window.restore()
                    client.window.resize(win_w, win_h)
                except Exception:
                    pass

            return created, placed_rect

    def _resolve_ua_id(self, client: NexaBrowser, ua_input: str) -> str:
        """Match an existing UA by ID, name, or value; otherwise save it as a custom UA."""
        with self.ua_lock:
            ua_list = client.user_agent.list() or []
            target_lower = ua_input.casefold()

            for item in ua_list:
                item_id = str(item.get("id", ""))
                item_name = str(item.get("name", ""))
                item_value = str(item.get("value", ""))
                if (
                    item_id == ua_input
                    or item_name.casefold() == target_lower
                    or item_value == ua_input
                ):
                    return item_id

            created = client.user_agent.add(name="Runner Custom UA", value=ua_input)
            ua_id = created.get("id")
            if not ua_id:
                raise NexaAutomationError("Failed to create custom User Agent.")
            return str(ua_id)

    def _claim_top_n_number(self, browser: NexaBrowser) -> dict | None:
        """Atomically claim the topmost N-state number and switch its status to U."""
        with self.number_lock:
            entries = browser.numbers.list() or []
            n_entries = [
                (pos, item)
                for pos, item in enumerate(entries)
                if str(item.get("status", "")).strip().upper() == "N"
                and str(item.get("value", "")).strip()
            ]
            if not n_entries:
                self._set_stat(n_left=0)
                return None

            pos, item = n_entries[0]
            index = item.get("index", pos)
            entry_id = item.get("id")
            value = str(item.get("value", "")).strip()

            browser.numbers.set_status(index, "U")
            self._set_stat(n_left=len(n_entries) - 1)
            self._update_stat(u_used=1)
            return {"index": index, "id": entry_id, "value": value}

    def _move_number_to_lucky(self, browser: NexaBrowser, claimed: dict) -> bool:
        """Move a claimed number from Numbers to Lucky Numbers safely under lock."""
        with self.number_lock:
            target_id = claimed.get("id")
            target_value = claimed["value"]

            browser.lucky_numbers.add(target_value)

            entries = browser.numbers.list() or []
            remove_index = None
            for pos, item in enumerate(entries):
                idx = item.get("index", pos)
                if target_id is not None and item.get("id") == target_id:
                    remove_index = idx
                    break
                if (
                    remove_index is None
                    and str(item.get("value", "")).strip() == target_value
                    and str(item.get("status", "")).strip().upper() == "U"
                ):
                    remove_index = idx

            if remove_index is not None:
                browser.numbers.remove(remove_index)
                self._update_stat(moved_del=1)
                return True
            return False

    def _wait_random_action_time(self, min_ms: int, max_ms: int) -> int:
        delay_ms = random.randint(min_ms, max_ms)
        time.sleep(delay_ms / 1000.0)
        return delay_ms

    def _dismiss_allow_all_if_present(
        self,
        client: NexaBrowser,
        tag: str,
        action_min_ms: int,
        action_max_ms: int,
    ) -> bool:
        """Check main document and same-origin iframes for an 'Allow all' button and click it."""
        js_allow = r"""
        (() => {
            const findInDoc = (doc) => {
                if (!doc) return null;
                doc.querySelectorAll('[data-nexa-allow-all]').forEach(el => {
                    el.removeAttribute('data-nexa-allow-all');
                });

                const isVisible = (el) => {
                    if (!el) return false;
                    const style = (doc.defaultView || window).getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
                        return false;
                    }
                    const rect = el.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                };

                const candidates = Array.from(doc.querySelectorAll(
                    'button, [role="button"], a, input[type="submit"], input[type="button"], div, span'
                )).filter(el => {
                    if (!isVisible(el)) return false;
                    const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '')
                        .trim().replace(/\s+/g, ' ').toLowerCase();
                    return txt.length > 0 && txt.length <= 50 && txt.includes('allow all');
                });

                if (!candidates.length) return null;

                const raw = candidates.sort((a, b) =>
                    (a.innerText || a.value || '').length - (b.innerText || b.value || '').length
                )[0];
                const clickable = raw.closest('button, [role="button"], a, input[type="submit"], input[type="button"]') || raw;
                clickable.scrollIntoView({ behavior: 'instant', block: 'center' });
                clickable.setAttribute('data-nexa-allow-all', '1');
                return clickable;
            };

            const mainTarget = findInDoc(document);
            if (mainTarget) return { in_iframe: false, selector: '[data-nexa-allow-all="1"]' };

            for (const frame of Array.from(document.querySelectorAll('iframe'))) {
                try {
                    const fTarget = findInDoc(frame.contentDocument);
                    if (fTarget) {
                        fTarget.click();
                        return { in_iframe: true, selector: null };
                    }
                } catch (e) {}
            }
            return null;
        })()
        """
        res = client.evaluate(js_allow)
        if not isinstance(res, dict):
            return False

        waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
        self.log(f"{tag} 'Allow all' detected. Waited {waited_ms}ms, clicking...")

        if not res.get("in_iframe") and res.get("selector"):
            try:
                client.click(str(res["selector"]))
            except Exception:
                pass
            client.evaluate(
                """(() => {
                    const el = document.querySelector('[data-nexa-allow-all="1"]');
                    if (el) el.click();
                })()"""
            )
        time.sleep(0.6)
        return True

    def _wait_for_search_page_and_dismiss_allow_all(
        self,
        client: NexaBrowser,
        tag: str,
        action_min_ms: int,
        action_max_ms: int,
        timeout: float = 30.0,
    ) -> str:
        """Wait for real page load, dismiss optional 'Allow all' popup, then tag number input."""
        deadline = time.monotonic() + timeout

        # 1. Wait until navigation leaves about:blank and DOM is ready
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            ready = client.evaluate(
                "window.location.href !== 'about:blank' && document.readyState === 'complete'"
            )
            if ready:
                break
            time.sleep(0.25)

        # 2. Give the 'Allow all' overlay up to 1.5s to pop up and dismiss it if shown
        popup_deadline = min(deadline, time.monotonic() + 1.5)
        while time.monotonic() < popup_deadline:
            if self._dismiss_allow_all_if_present(client, tag, action_min_ms, action_max_ms):
                break
            time.sleep(0.25)

        # 3. Now locate & tag the number input above Search
        js_input = r"""
        (() => {
            document.querySelectorAll('[data-nexa-number-input]').forEach(el => {
                el.removeAttribute('data-nexa-number-input');
            });

            const isVisible = (el) => {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
                    return false;
                }
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            };

            const buttons = Array.from(document.querySelectorAll(
                'button, input[type="submit"], input[type="button"], a, [role="button"]'
            ));
            const searchBtn = buttons.find(el => {
                if (!isVisible(el)) return false;
                const txt = (el.innerText || el.value || el.textContent || '').trim().toLowerCase();
                return txt === 'search';
            });
            if (!searchBtn) return null;

            const searchRect = searchBtn.getBoundingClientRect();
            const inputs = Array.from(document.querySelectorAll(
                'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="checkbox"]):not([type="radio"])'
            )).filter(isVisible);

            if (!inputs.length) return null;

            const above = inputs
                .filter(inp => inp.getBoundingClientRect().bottom <= searchRect.top + 8)
                .sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom);

            const target = above[0] || inputs[0];
            target.setAttribute('data-nexa-number-input', '1');
            return 'input[data-nexa-number-input="1"]';
        })()
        """
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            self._dismiss_allow_all_if_present(client, tag, action_min_ms, action_max_ms)
            selector = client.evaluate(js_input)
            if selector:
                return str(selector)
            time.sleep(0.25)

        raise TimeoutError("Timed out waiting for the number field and Search button.")

    def _detect_post_search_branch(self, client: NexaBrowser, timeout: float = 30.0) -> str:
        """Poll the page after Search until Branch 1, 2, 3, or 4 is detected."""
        js = r"""
        (() => {
            const isVisible = (el) => {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
                    return false;
                }
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            };

            const elements = Array.from(document.querySelectorAll(
                'button, a, input[type="submit"], input[type="button"], [role="button"], div, span'
            )).filter(el => {
                if (!isVisible(el)) return false;
                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
                return txt.length > 0 && txt.length <= 60;
            });

            const texts = elements.map(el =>
                (el.innerText || el.value || el.getAttribute('aria-label') || '')
                    .trim()
                    .replace(/\s+/g, ' ')
                    .toLowerCase()
            );

            if (texts.some(t => t.includes('again'))) return 'branch_1';
            if (texts.some(t => t.includes('create new account'))) return 'branch_2';
            if (texts.some(t => t === 'back' || t.includes('back'))) return 'branch_3';
            if (texts.some(t => t.includes('another'))) return 'branch_4';
            return null;
        })()
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            branch = client.evaluate(js)
            if branch:
                return str(branch)
            time.sleep(0.25)

        debug_text = client.evaluate("document.body ? document.body.innerText.slice(0, 300) : ''")
        self.log(f"[DEBUG] Page text on timeout: {debug_text!r}")
        raise TimeoutError("Timed out waiting for a recognized branch after clicking Search.")

    def _tag_row_above_back(self, client: NexaBrowser, timeout: float = 15.0) -> str:
        """Find and tag the clickable row directly above the Back button."""
        js = r"""
        (() => {
            document.querySelectorAll('[data-nexa-back-row]').forEach(el => {
                el.removeAttribute('data-nexa-back-row');
            });

            const isVisible = (el) => {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
                    return false;
                }
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            };

            const buttons = Array.from(document.querySelectorAll(
                'button, a, input[type="submit"], input[type="button"], [role="button"], div, span'
            )).filter(isVisible);

            const backBtn = buttons.find(el => {
                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase();
                return txt === 'back' || (txt.length <= 20 && txt.includes('back'));
            });
            if (!backBtn) return null;

            const backRect = backBtn.getBoundingClientRect();

            const candidates = Array.from(document.querySelectorAll(
                'a, button, [role="button"], [role="listitem"], li, div[onclick], div[tabindex]'
            )).filter(el => {
                if (el === backBtn || el.contains(backBtn) || !isVisible(el)) return false;
                const rect = el.getBoundingClientRect();
                if (rect.bottom > backRect.top + 8) return false;
                if (rect.height < 24 || rect.width < 100) return false;
                return true;
            });

            if (!candidates.length) return null;

            const leafRows = candidates.filter(el =>
                !candidates.some(other => other !== el && el.contains(other))
            );
            const pool = leafRows.length ? leafRows : candidates;

            pool.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom);

            const target = pool[0];
            target.setAttribute('data-nexa-back-row', '1');
            return '[data-nexa-back-row="1"]';
        })()
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            selector = client.evaluate(js)
            if selector:
                return str(selector)
            time.sleep(0.25)
        raise TimeoutError("Could not find a clickable row above the Back button.")

    def _wait_and_tag_button_contains(self, client: NexaBrowser, keyword: str, timeout: float = 30.0) -> str:
        """Wait for a visible button/link containing keyword (case-insensitive) and tag it."""
        target_lower = keyword.strip().lower()
        js = f"""
        (() => {{
            document.querySelectorAll('[data-nexa-btn-match]').forEach(el => {{
                el.removeAttribute('data-nexa-btn-match');
            }});

            const isVisible = (el) => {{
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {{
                    return false;
                }}
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            }};

            const elements = Array.from(document.querySelectorAll(
                'button, a, input[type="submit"], input[type="button"], [role="button"], div, span'
            )).filter(el => {{
                if (!isVisible(el)) return false;
                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '')
                    .trim().replace(/\\s+/g, ' ').toLowerCase();
                return txt.length > 0 && txt.length <= 60 && txt.includes({target_lower!r});
            }});

            if (!elements.length) return null;

            const exact = elements.find(el =>
                (el.innerText || el.value || el.getAttribute('aria-label') || '')
                    .trim().replace(/\\s+/g, ' ').toLowerCase() === {target_lower!r}
            );
            const target = exact || elements.sort((a, b) =>
                (a.innerText || a.value || '').length - (b.innerText || b.value || '').length
            )[0];

            target.setAttribute('data-nexa-btn-match', '1');
            return '[data-nexa-btn-match="1"]';
        }})()
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            selector = client.evaluate(js)
            if selector:
                return str(selector)
            time.sleep(0.25)
        raise TimeoutError(f"Button containing {keyword!r} did not appear within {timeout}s.")

    def _wait_for_sms_or_email_page(
        self,
        client: NexaBrowser,
        allow_email_subbranch: bool = False,
        timeout: float = 30.0,
    ) -> tuple[str, str | None]:
        """Wait for Continue page and detect SMS option (or email-only if allow_email_subbranch=True)."""
        js = f"""
        (() => {{
            document.querySelectorAll('[data-nexa-sms-option]').forEach(el => {{
                el.removeAttribute('data-nexa-sms-option');
            }});

            const isVisible = (el) => {{
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {{
                    return false;
                }}
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            }};

            const buttons = Array.from(document.querySelectorAll(
                'button, a, input[type="submit"], input[type="button"], [role="button"], div, span'
            )).filter(isVisible);
            const hasContinue = buttons.some(el => {{
                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase();
                return txt === 'continue' || (txt.length <= 25 && txt.includes('continue'));
            }});
            if (!hasContinue) return null;

            const smsRegex = /\\bsms\\b/i;
            const emailRegex = /\\bemail\\b/i;

            const radios = Array.from(document.querySelectorAll('input[type="radio"]')).filter(isVisible);
            for (const radio of radios) {{
                let container = radio.closest('label, li, tr, [role="radio"], [role="listitem"], div');
                let hops = 0;
                while (container && hops < 4) {{
                    const txt = (container.innerText || container.textContent || '').trim();
                    if (smsRegex.test(txt)) {{
                        radio.setAttribute('data-nexa-sms-option', '1');
                        return {{ type: 'sms', selector: 'input[data-nexa-sms-option="1"]' }};
                    }}
                    container = container.parentElement;
                    hops++;
                }}
            }}

            const rows = Array.from(document.querySelectorAll('label, [role="radio"], li, div')).filter(isVisible);
            const smsMatched = rows
                .filter(el => smsRegex.test((el.innerText || el.textContent || '').trim()))
                .sort((a, b) => (a.innerText || '').length - (b.innerText || '').length);

            if (smsMatched.length) {{
                smsMatched[0].setAttribute('data-nexa-sms-option', '1');
                return {{ type: 'sms', selector: '[data-nexa-sms-option="1"]' }};
            }}

            if ({'true' if allow_email_subbranch else 'false'}) {{
                const bodyText = (document.body ? document.body.innerText : '') || '';
                if (emailRegex.test(bodyText)) {{
                    return {{ type: 'email', selector: null }};
                }}
            }}

            return null;
        }})()
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                raise NexaAutomationError("Stopped by user.")
            result = client.evaluate(js)
            if isinstance(result, dict) and result.get("type"):
                return str(result["type"]), result.get("selector")
            time.sleep(0.25)
        raise TimeoutError("Timed out waiting for the SMS/Email option and Continue button.")

    def _run_another_sms_continue_step(
        self,
        client: NexaBrowser,
        tag: str,
        action_min_ms: int,
        action_max_ms: int,
        allow_email_subbranch: bool = False,
    ) -> str:
        """Click 'another', then select SMS and click Continue. Returns 'sms' or 'email_subbranch'."""
        another_selector = self._wait_and_tag_button_contains(client, "another", timeout=30.0)
        waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
        self.log(f"{tag} Waited {waited_ms}ms, clicking 'another'...")
        client.click(another_selector)

        option_type, sms_selector = self._wait_for_sms_or_email_page(
            client, allow_email_subbranch=allow_email_subbranch, timeout=30.0
        )
        if option_type == "email":
            return "email_subbranch"

        waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
        self.log(f"{tag} Waited {waited_ms}ms, selecting SMS option...")
        client.click(sms_selector)

        continue_selector = self._wait_and_tag_button_contains(client, "continue", timeout=15.0)
        waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
        self.log(f"{tag} Waited {waited_ms}ms, clicking 'Continue'...")
        client.click(continue_selector)
        self.log(f"{tag} Clicked 'Continue'.")
        return "sms"

    def _run_repeat_loop(
        self,
        client: NexaBrowser,
        tag: str,
        action_min_ms: int,
        action_max_ms: int,
        repeat_enabled: bool,
        repeat_count: int,
    ):
        """Run the end-of-branch Repeat loop for Branch 3 and Branch 4."""
        if not repeat_enabled or repeat_count <= 0:
            return

        for cycle in range(1, repeat_count + 1):
            if self.stop_event.is_set():
                return
            self.log(f"{tag} [Repeat {cycle}/{repeat_count}] Running another -> SMS -> Continue...")
            self._run_another_sms_continue_step(
                client,
                tag,
                action_min_ms,
                action_max_ms,
                allow_email_subbranch=False,
            )

    def _run_profile_task(
        self,
        task_index: int,
        url: str,
        ua_input: str,
        action_min_ms: int,
        action_max_ms: int,
        fresh_number_enabled: bool,
        repeat_enabled: bool,
        repeat_count: int,
    ):
        if self.stop_event.is_set():
            return

        self._update_stat(running=1)
        had_error = False
        try:
            browser = NexaBrowser()
            col_num = ((task_index - 1) % 3) + 1
            self.log(f"[Task #{task_index}] Creating new profile (Column {col_num})...")
            created, placed_rect = self._create_unique_profile_and_cascade(browser, task_index)

            profile_name = created.get("name") or f"Task-{task_index}"
            window_id = created.get("window_id")
            if not window_id:
                raise NexaAutomationError("Profile created but no window_id returned.")

            tag = f"[Task #{task_index} | {profile_name} | Col {col_num}]"
            if placed_rect:
                x, y, w, h = placed_rect
                self.log(f"{tag} Positioned window at ({x}, {y}) size {w}x{h}")

            client = browser.for_window(window_id)

            # 1. Apply User Agent before loading URL
            if ua_input:
                ua_id = self._resolve_ua_id(client, ua_input)
                client.user_agent.apply(ua_id)
                self.log(f"{tag} Applied User Agent: {ua_input}")

            # 2. Main repeatable workflow loop
            attempt = 0
            while not self.stop_event.is_set():
                attempt += 1
                self.log(f"{tag} [Attempt #{attempt}] Loading URL: {url}")
                loaded_url = client.navigate(url)
                self.log(f"{tag} Loaded: {loaded_url}")

                # Wait for real page load, dismiss optional 'Allow all', then locate number input
                input_selector = self._wait_for_search_page_and_dismiss_allow_all(
                    client, tag, action_min_ms, action_max_ms, timeout=30.0
                )

                claimed = self._claim_top_n_number(browser)
                if claimed is None:
                    self.log(f"{tag} No N-state number available. Stopping this profile.")
                    return

                number_value = claimed["value"]
                self.log(
                    f"{tag} Claimed number [{claimed['index']}]: {number_value} (status set to U)"
                )

                client.fill(input_selector, number_value)
                self.log(f"{tag} Entered number into field.")

                # Final check in case 'Allow all' popped up right before clicking Search
                self._dismiss_allow_all_if_present(client, tag, action_min_ms, action_max_ms)

                waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
                self.log(f"{tag} Waited {waited_ms}ms, clicking Search...")
                client.click_text("Search")
                self.log(f"{tag} Clicked Search. Detecting branch...")

                branch = self._detect_post_search_branch(client, timeout=30.0)
                self.log(f"{tag} Detected {branch.upper()}.")

                if branch == "branch_1":
                    self.log(f"{tag} Branch 1 (Again): Clearing browser data and repeating...")
                    client.browser.full_clean()
                    continue

                if branch == "branch_2":
                    if fresh_number_enabled:
                        moved = self._move_number_to_lucky(browser, claimed)
                        self.log(
                            f"{tag} Branch 2 (Create new account): Moved {number_value} "
                            f"to Lucky Numbers (removed from main list: {moved})."
                        )
                    else:
                        self.log(
                            f"{tag} Branch 2 (Create new account): Fresh Number is OFF; "
                            f"kept {number_value} in U state."
                        )
                    self.log(f"{tag} Clearing browser data and repeating...")
                    client.browser.full_clean()
                    continue

                if branch == "branch_3":
                    row_selector = self._tag_row_above_back(client, timeout=15.0)
                    waited_ms = self._wait_random_action_time(action_min_ms, action_max_ms)
                    self.log(f"{tag} Branch 3 (Back): Waited {waited_ms}ms, clicking row above Back...")
                    client.click(row_selector)

                    self._run_another_sms_continue_step(
                        client,
                        tag,
                        action_min_ms,
                        action_max_ms,
                        allow_email_subbranch=False,
                    )
                    self._update_stat(b34_hit=1)
                    self._run_repeat_loop(
                        client,
                        tag,
                        action_min_ms,
                        action_max_ms,
                        repeat_enabled,
                        repeat_count,
                    )
                    break

                if branch == "branch_4":
                    self.log(f"{tag} Branch 4 (another): Checking SMS / Email...")
                    outcome = self._run_another_sms_continue_step(
                        client,
                        tag,
                        action_min_ms,
                        action_max_ms,
                        allow_email_subbranch=True,
                    )
                    if outcome == "email_subbranch":
                        self.log(
                            f"{tag} Branch 4 Sub-branch (Email found instead of SMS): "
                            f"Running Full Clean and repeating from URL load..."
                        )
                        client.browser.full_clean()
                        continue

                    self._update_stat(b34_hit=1)
                    self._run_repeat_loop(
                        client,
                        tag,
                        action_min_ms,
                        action_max_ms,
                        repeat_enabled,
                        repeat_count,
                    )
                    break

                # --- Future branches can be added here ---
                break

            self.log(f"{tag} Completed (window kept open).")
        except Exception as exc:
            had_error = True
            self._update_stat(errors=1)
            self.log(f"[Task #{task_index}] Error: {exc}")
        finally:
            self._update_stat(running=-1, completed=0 if had_error else 1)

    def _run_manager(
        self,
        url: str,
        ua_input: str,
        total_profiles: int,
        max_workers: int,
        action_min_ms: int,
        action_max_ms: int,
        fresh_number_enabled: bool,
        repeat_enabled: bool,
        repeat_count: int,
    ):
        try:
            if max_workers == 1:
                for idx in range(1, total_profiles + 1):
                    if self.stop_event.is_set():
                        break
                    self._run_profile_task(
                        idx,
                        url,
                        ua_input,
                        action_min_ms,
                        action_max_ms,
                        fresh_number_enabled,
                        repeat_enabled,
                        repeat_count,
                    )
            else:
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = [
                        executor.submit(
                            self._run_profile_task,
                            idx,
                            url,
                            ua_input,
                            action_min_ms,
                            action_max_ms,
                            fresh_number_enabled,
                            repeat_enabled,
                            repeat_count,
                        )
                        for idx in range(1, total_profiles + 1)
                    ]
                    for future in as_completed(futures):
                        future.result()
        finally:
            self.is_running = False
            self._set_controls_state(False)
            self._refresh_report_ui()
            self.log("--- Finished ---")


def main():
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    root = tk.Tk()
    NexaRunnerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
