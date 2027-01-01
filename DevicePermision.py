import os
import sys
import tempfile
import threading
import subprocess
import webbrowser
import urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import tkinter as tk
from tkinter import messagebox

# ==========================================================
# 1. Allowed System UUIDs and Expiry Dates
# Format: "SYSTEM-UUID": "YYYY-MM-DD"
# (Access remains valid for the entire expiry date; expires the next day)
# ==========================================================
ALLOWED_DEVICES = {
    "9C60BAF6-66BB-5E6F-C07C-4E66F9AC88BA": "2027-12-20", #my pc
    "03000200-0400-0500-0006-000700080009": "2027-01-31", #anukul sujon free
    "34444335-3132-4B44-5050-28C5C83860FF": "2026-12-30", #niloy lpu
    "C34EFB74-8E7F-42ED-85F8-B2FBDE406AC0": "2026-12-31", #vagna
    "930C844A-8E87-F757-9F55-E6F8F36586EE": "2027-01-03", #rh riad paid.........
    #"2CA9CB89-0EB7-11EA-8355-C809A858047F": "2026-12-20",
    "3873CCA2-7DD1-C347-70AD-FC3497C5C504": "2027-01-21", #shoishob free
   # "03FF0210-04E0-057A-5A06-260700080009": "2026-01-20", 
    "85B25D23-1530-11EB-80E8-5405DBBB55DE": "2026-12-27", #pabon pal ........
    "D90283D2-A411-160E-A5F4-08BFB8824E99": "2027-01-11",#antor free
    "2CA9CB89-0EB7-11EA-8355-C809A858047F": "2026-12-27",#anukul f ........
   # "BB10E17D-0069-4F74-BF3D-8C8A9C13AE8F": "2026-12-23",#trial
    "FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF": "2027-01-07",#eamin rahman .......
    "03D502E0-045E-0534-5606-020700080009": "2027-01-07",#shiba chandra......
    "9B984CAD-4551-4D8D-AA5A-68353C1677BD": "2026-12-31", #sobbosaci
    "65CD124A-B215-11E7-A11F-081DE402209A": "2027-01-01", #morsalin sakib
    "56686567-9698-B01B-A98F-345A60033844": "2026-12-28", #newton sakib
    "D679B878-8462-4718-AA8A-345A604DC3A6": "2027-01-02", #habib sakib
    "DCD01F7D-A582-601C-AC63-345A6053B320": "2027-01-02", #merab sakib
    "AC2DCE46-072A-9418-A1A9-345A60EE2A25": "2027-01-03", #pc clone master
    "5E20862D-1BB1-9438-1B72-564FD740BFF9": "2027-01-03", #niloy biswas
    "035E02D8-04D3-05EF-DE06-140700080009": "2027-01-03", #five zone sakib
    "F958FE88-A84A-7A1B-A5CC-FC9D0522FCE9": "2027-01-04", #habiba sakib
    "628BD44C-2216-11B2-A85C-B03A3488BDCD": "2027-01-04", #yahai
    "EF365901-3798-9B48-8AF2-E93F3ADC8B97": "2027-01-04", #biplob mama
    "DE11EA1C-F388-2643-5F1D-F6A7E00C1299": "2027-01-04", #shoishob er dada
    "522E0B0E-C4D4-4B7A-B451-0CDDB33BC871": "2027-01-10", #joy dada
    "C49FDB5F-F8D0-11E8-A1FE-4842C805504E": "2027-01-01", #sumon roy
    




    
    




    
    
    # "ANOTHER-SYSTEM-UUID-HERE": "2026-12-31",
}

# Timezone offset in hours (UTC+6 = 6, UTC+5:30 = 5.5)
TIMEZONE_OFFSET_HOURS = 6

# Telegram contact details
ADMIN_HANDLE = "@NexaSupport134"
CHANNEL_URL = "https://t.me/NexaBrowse"

# ==========================================================
# 2. Method URLs (Set None to show "Updating")
# Replace None with a URL whenever a method is ready
# ==========================================================
FB_METHODS = [
    ("NumberM1", "https://raw.githubusercontent.com/sowrovray37771-glitch/NexaAura/refs/heads/main/Number_M1.py"),
    ("NumberM2", None),
    ("PC Clone", "https://raw.githubusercontent.com/sowrovray37771-glitch/NexaAura/refs/heads/main/PC_Clone.py"),
    ("EmailM1", None),
    ("EmailM2", None),
]

INSTA_METHOD_TARGET = None  # Shows "Updating" while None

# Servers used for online date verification
DATE_CHECK_URLS = [
    "https://www.google.com",
    "https://www.cloudflare.com",
    "https://www.microsoft.com",
    "https://github.com",
]

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def get_system_uuid() -> str:
    """Retrieve the Windows System UUID (supports Windows 10 and 11)."""
    # Method 1: PowerShell CIM
    try:
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_ComputerSystemProduct).UUID",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
        ).strip()
        if out:
            return out.upper()
    except Exception:
        pass

    # Method 2: Fallback to WMIC
    try:
        out = subprocess.check_output(
            ["wmic", "csproduct", "get", "uuid"],
            text=True,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
        )
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        for line in lines:
            if line.lower() != "uuid":
                return line.upper()
    except Exception:
        pass

    return ""


def get_online_date():
    """Fetch the real current date from HTTP Date headers."""
    tz = timezone(timedelta(hours=TIMEZONE_OFFSET_HOURS))
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    for url in DATE_CHECK_URLS:
        try:
            req = urllib.request.Request(url, headers=headers, method="HEAD")
            with urllib.request.urlopen(req, timeout=6) as resp:
                date_header = resp.headers.get("Date")
                if date_header:
                    dt = parsedate_to_datetime(date_header)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    return dt.astimezone(tz).date()
        except Exception:
            continue
    return None


def download_script_to_temp(url: str) -> str:
    """Download the target Python script into %TEMP% and return its file path."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        code_bytes = resp.read()

    if not code_bytes or not code_bytes.strip():
        raise ValueError("Downloaded script is empty.")

    tmp = tempfile.NamedTemporaryFile(
        mode="wb", prefix="nexa_run_", suffix=".py", delete=False
    )
    try:
        tmp.write(code_bytes)
        return tmp.name
    finally:
        tmp.close()


class NexaLauncherApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Nexa Launcher")
        self.root.geometry("420x360")
        self.root.resizable(False, False)
        self.root.configure(bg="#111827")

        self.pending_script_path = None
        self.pending_label = None
        self.expiry_str = ""
        self.device_uuid = ""
        self.is_downloading = False

        self.container = tk.Frame(self.root, bg="#111827", padx=22, pady=18)
        self.container.pack(fill="both", expand=True)

        self._center_window()
        self.show_loading("Checking device & online date...")
        threading.Thread(target=self._verify_worker, daemon=True).start()

    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max((sw - w) // 2, 0)
        y = max((sh - h) // 2, 0)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _clear(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    def _make_button(self, parent, text, command, bg="#2563EB", fg="#FFFFFF", hover="#1D4ED8"):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            pady=8,
        )

    def show_loading(self, message: str):
        self._clear()
        tk.Label(
            self.container,
            text="NEXA LAUNCHER",
            bg="#111827",
            fg="#38BDF8",
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(55, 12))

        tk.Label(
            self.container,
            text=message,
            bg="#111827",
            fg="#D1D5DB",
            font=("Segoe UI", 10),
        ).pack(pady=6)

    def _verify_worker(self):
        device_uuid = get_system_uuid()
        self.device_uuid = device_uuid

        normalized_devices = {
            k.strip().upper(): v.strip() for k, v in ALLOWED_DEVICES.items()
        }

        if not device_uuid or device_uuid not in normalized_devices:
            self.root.after(0, lambda: self.show_uuid_failed(device_uuid or "UNAVAILABLE"))
            return

        expiry_str = normalized_devices[device_uuid]
        try:
            expiry_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        except ValueError:
            self.root.after(0, self.show_date_expired)
            return

        online_date = get_online_date()
        if online_date is None:
            self.root.after(0, self.show_network_error)
            return

        # Active for the full expiry date (online_date <= expiry_date)
        if online_date > expiry_date:
            self.root.after(0, self.show_date_expired)
            return

        self.expiry_str = expiry_str
        self.root.after(0, self.show_main_menu)

    def show_network_error(self):
        self._clear()
        tk.Label(
            self.container,
            text="Internet Connection Required",
            bg="#111827",
            fg="#F59E0B",
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(45, 10))

        tk.Label(
            self.container,
            text="Could not verify the online date.\nPlease check your internet connection and try again.",
            bg="#111827",
            fg="#E5E7EB",
            font=("Segoe UI", 10),
            justify="center",
        ).pack(pady=(0, 22))

        def retry():
            self.show_loading("Checking device & online date...")
            threading.Thread(target=self._verify_worker, daemon=True).start()

        self._make_button(self.container, "Retry", retry, bg="#2563EB").pack(fill="x", pady=5)
        self._make_button(
            self.container, "Close", self.root.destroy, bg="#374151", hover="#4B5563"
        ).pack(fill="x", pady=5)

    def show_uuid_failed(self, device_uuid: str):
        self._clear()
        msg = (
            f"UUID: {device_uuid}\n"
            f"Subscription Need.\n"
            f"Sent your UUID to admin.\n"
            f"Contact telegram\n"
            f"Admin: {ADMIN_HANDLE}\n"
            f"Channel: {CHANNEL_URL}"
        )

        tk.Label(
            self.container,
            text="Access Denied",
            bg="#111827",
            fg="#F87171",
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(6, 10))

        box = tk.Text(
            self.container,
            height=7,
            bg="#1F2937",
            fg="#F9FAFB",
            font=("Consolas", 9),
            relief="flat",
            padx=10,
            pady=10,
            wrap="word",
        )
        box.insert("1.0", msg)
        box.configure(state="disabled")
        box.pack(fill="x", pady=(0, 14))

        copy_btn = None

        def copy_uuid():
            self.root.clipboard_clear()
            self.root.clipboard_append(device_uuid)
            self.root.update()
            copy_btn.configure(text="UUID Copied!", bg="#059669")
            self.root.after(1600, lambda: copy_btn.configure(text="Copy UUID", bg="#2563EB"))

        copy_btn = self._make_button(self.container, "Copy UUID", copy_uuid, bg="#2563EB")
        copy_btn.pack(fill="x", pady=4)

        btn_row = tk.Frame(self.container, bg="#111827")
        btn_row.pack(fill="x", pady=(4, 0))

        self._make_button(
            btn_row,
            "Open Channel",
            lambda: webbrowser.open(CHANNEL_URL),
            bg="#0284C7",
            hover="#0369A1",
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        self._make_button(
            btn_row,
            "Close",
            self.root.destroy,
            bg="#374151",
            hover="#4B5563",
        ).pack(side="right", fill="x", expand=True, padx=(4, 0))

    def show_date_expired(self):
        self._clear()
        msg = (
            "Subscription Date Over.\n\n"
            "Subscription Need.\n\n"
            "Contact telegram\n"
            f"Admin: {ADMIN_HANDLE}\n"
            f"Channel: {CHANNEL_URL}"
        )

        tk.Label(
            self.container,
            text="Subscription Expired",
            bg="#111827",
            fg="#F87171",
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(6, 10))

        box = tk.Text(
            self.container,
            height=8,
            bg="#1F2937",
            fg="#F9FAFB",
            font=("Consolas", 9),
            relief="flat",
            padx=10,
            pady=10,
            wrap="word",
        )
        box.insert("1.0", msg)
        box.configure(state="disabled")
        box.pack(fill="x", pady=(0, 14))

        btn_row = tk.Frame(self.container, bg="#111827")
        btn_row.pack(fill="x", pady=(4, 0))

        self._make_button(
            btn_row,
            "Open Channel",
            lambda: webbrowser.open(CHANNEL_URL),
            bg="#0284C7",
            hover="#0369A1",
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        self._make_button(
            btn_row,
            "Close",
            self.root.destroy,
            bg="#374151",
            hover="#4B5563",
        ).pack(side="right", fill="x", expand=True, padx=(4, 0))

    def show_main_menu(self):
        self._clear()
        tk.Label(
            self.container,
            text="Select Method",
            bg="#111827",
            fg="#38BDF8",
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(14, 4))

        tk.Label(
            self.container,
            text=f"Verified  |  Valid Until: {self.expiry_str}",
            bg="#111827",
            fg="#34D399",
            font=("Segoe UI", 9),
        ).pack(pady=(0, 26))

        self._make_button(
            self.container, "FB method", self.show_fb_method_menu, bg="#2563EB", hover="#1D4ED8"
        ).pack(fill="x", pady=8)

        self._make_button(
            self.container, "Insta method", self._on_insta_method, bg="#4F46E5", hover="#4338CA"
        ).pack(fill="x", pady=8)

        self._make_button(
            self.container, "Exit", self.root.destroy, bg="#374151", hover="#4B5563"
        ).pack(fill="x", pady=(22, 0))

    def _on_insta_method(self):
        if not INSTA_METHOD_TARGET:
            messagebox.showinfo("Insta method", "Updating")
            return
        self._launch_url("Insta method", INSTA_METHOD_TARGET)

    def show_fb_method_menu(self):
        self._clear()
        tk.Label(
            self.container,
            text="FB Method",
            bg="#111827",
            fg="#38BDF8",
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(0, 10))

        for label, target_url in FB_METHODS:
            color = "#2563EB" if target_url else "#374151"
            hover = "#1D4ED8" if target_url else "#4B5563"
            self._make_button(
                self.container,
                label,
                lambda l=label, u=target_url: self._on_fb_item(l, u),
                bg=color,
                hover=hover,
            ).pack(fill="x", pady=4)

        self._make_button(
            self.container,
            "Back",
            self.show_main_menu,
            bg="#1F2937",
            fg="#9CA3AF",
            hover="#374151",
        ).pack(fill="x", pady=(10, 0))

    def _on_fb_item(self, label: str, target_url):
        if self.is_downloading:
            return
        if not target_url:
            messagebox.showinfo(label, "Updating")
            return
        self._launch_url(label, target_url)

    def _launch_url(self, label: str, url: str):
        self.is_downloading = True
        self.show_loading(f"Loading {label}...\nPlease wait...")

        def worker():
            try:
                temp_path = download_script_to_temp(url)
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_download_failed(label, e))
                return

            self.pending_script_path = temp_path
            self.pending_label = label
            # Close launcher GUI before starting the selected script's GUI
            self.root.after(0, self.root.destroy)

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_failed(self, label: str, exc: Exception):
        self.is_downloading = False
        messagebox.showerror("Download Error", f"Failed to load {label}:\n{exc}")
        self.show_fb_method_menu()

    def run(self):
        self.root.mainloop()
        return self.pending_label, self.pending_script_path


def main():
    app = NexaLauncherApp()
    label, script_path = app.run()

    if script_path:
        print(f"[NexaLauncher] Starting {label}...", flush=True)
        try:
            # Inherit environment variables (NEXA_AUTOMATION_PORT and TOKEN)
            subprocess.run(
                [sys.executable, script_path],
                env=os.environ.copy(),
                check=False,
            )
        finally:
            try:
                if os.path.exists(script_path):
                    os.remove(script_path)
            except OSError:
                pass


if __name__ == "__main__":
    main()
