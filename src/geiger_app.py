#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Geigerzaehler-GUI fuer Radioactive@Home-DIY-Zaehler (VID_16C0 & PID_05DF, Board V2.x).

Das Geraet liefert 129-Byte-HID-Feature-Reports:
  Byte 0    : Report-ID
  Byte 1..4 : eigene Laufzeit in ms (32-Bit, little-endian)
  Byte 5..8 : kumulierte Röhrenimpulse (32-Bit, little-endian)

Kalibrierung (Projektfaktor Radioactive@Home): 171.232876 CPM = 1 µSv/h

Bedienung:
  Doppelklick auf die EXE -> Programm startet die Messung automatisch.
  Die Rate (CPM und µSv/h) wird als Kurve über der Zeit dargestellt und
  zusätzlich periodisch in geiger_log.csv geschrieben (gleicher Ordner).
"""
import sys, os, time, csv, math, ctypes
from ctypes import wintypes, Structure, byref, create_string_buffer, sizeof, c_char_p, POINTER, c_void_p, c_ubyte
import tkinter as tk
from tkinter import ttk, messagebox

CPM_PER_USVH = 171.232876          # Projektfaktor Radioactive@Home
POLL_MS = 1000                     # Abfrageintervall des Geräts
DEVICE_NAME = "Radioactive@Home Geigerzähler (GRS)"

# ---------------------------------------------------------------- HID-Zugriff
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
hid = ctypes.WinDLL('hid', use_last_error=True)


class GUID(Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wintypes.DWORD), ("Reserved", c_void_p)]


class HIDD_ATTRIBUTES(Structure):
    _fields_ = [("Size", wintypes.ULONG), ("VendorID", wintypes.USHORT), ("ProductID", wintypes.USHORT), ("VersionNumber", wintypes.USHORT)]


kernel32.CreateFileW.argtypes = [c_char_p, wintypes.DWORD, wintypes.DWORD, c_void_p, wintypes.DWORD, wintypes.DWORD, c_void_p]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.argtypes = [c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
setupapi.SetupDiGetClassDevsW.argtypes = [POINTER(GUID), c_char_p, c_void_p, wintypes.DWORD]
setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [wintypes.HANDLE, c_void_p, POINTER(GUID), wintypes.DWORD, POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [wintypes.HANDLE, POINTER(SP_DEVICE_INTERFACE_DATA), c_void_p, wintypes.DWORD, POINTER(wintypes.DWORD), c_void_p]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
hid.HidD_GetHidGuid.argtypes = [POINTER(GUID)]
hid.HidD_GetAttributes.argtypes = [wintypes.HANDLE, POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetAttributes.restype = wintypes.BOOL
hid.HidD_GetFeature.argtypes = [wintypes.HANDLE, c_void_p, wintypes.ULONG]
hid.HidD_GetFeature.restype = wintypes.BOOL


def find_counter():
    """Sucht den Geigerzähler über alle HID-Schnittstellen. Gibt (Handle, Revision) zurück."""
    g = GUID(); hid.HidD_GetHidGuid(byref(g))
    hdev = setupapi.SetupDiGetClassDevsW(byref(g), None, None, 0x12)
    if hdev == -1:
        raise OSError("SetupDiGetClassDevs fehlgeschlagen (err %d)" % ctypes.get_last_error())
    ifd = SP_DEVICE_INTERFACE_DATA(); ifd.cbSize = sizeof(ifd)
    i = 0
    while setupapi.SetupDiEnumDeviceInterfaces(hdev, None, byref(g), i, byref(ifd)):
        needed = wintypes.DWORD(0)
        setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, byref(ifd), None, 0, byref(needed), None)
        buf = create_string_buffer(needed.value if needed.value else 1024)
        ctypes.cast(buf, POINTER(SP_DEVICE_INTERFACE_DATA)).contents.cbSize = sizeof(SP_DEVICE_INTERFACE_DATA)
        ctypes.cast(buf, POINTER(wintypes.DWORD))[0] = 8
        if setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, byref(ifd), buf, needed, None, None):
            path = ctypes.cast(ctypes.addressof(buf) + 4, wintypes.LPWSTR).value
            h = kernel32.CreateFileW(path.encode('utf-16-le'), 0xC0000000, 0x3, None, 3, 0x80, None)
            if h != -1 and h is not None:
                attr = HIDD_ATTRIBUTES(); attr.Size = sizeof(attr)
                if hid.HidD_GetAttributes(h, byref(attr)) and attr.VendorID == 0x16C0 and attr.ProductID == 0x05DF:
                    return h, attr.VersionNumber
                kernel32.CloseHandle(h)
        i += 1
    raise OSError("Kein %s gefunden (USB\VID_16C0&PID_05DF)." % DEVICE_NAME)


def read_state(h):
    """Liest Feature-Report ID 0. Gibt (laufzeit_ms, zaehler) zurück."""
    buf = create_string_buffer(129); buf[0] = 0
    if not hid.HidD_GetFeature(h, buf, 129):
        raise OSError("Feature-Report fehlgeschlagen (err %d)" % ctypes.get_last_error())
    d = buf.raw
    return int.from_bytes(d[1:5], 'little'), int.from_bytes(d[5:9], 'little')


def app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------- GUI-App
class App:
    BIN_OPTIONS = [("30 s", 30), ("1 Min", 60), ("5 Min", 300), ("15 Min", 900)]

    def __init__(self, root, bin_interval=60):
        self.root = root
        root.title(DEVICE_NAME)
        root.geometry("960x560")
        root.minsize(720, 440)
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

        # Einzelinstanz-Sperre
        self.mutex = kernel32.CreateMutexW(None, False, "Global\\GeigerZaehlerGRS_16C0_05DF")
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            messagebox.showinfo("Bereits gestartet",
                                "Es läuft bereits eine Instanz des Geigerzähler-Programms.\n"
                                "Die Messung läuft bereits – bitte nur ein Fenster öffnen.")
            root.after(100, root.destroy)
            return

        self.handle = None
        self.revision = None
        self.running = True
        self.history = []            # (zeitstempel, cpm) abgeschlossene Bins
        self.bin_start = None
        self.bin_counts = None
        self.bin_interval = bin_interval
        self.total = None
        self.device_timer = None
        self.live_cpm = 0.0
        self.last_error = None

        self.log_path = os.path.join(app_dir(), "geiger_log.csv")
        self.log_on = tk.BooleanVar(value=True)
        self.log_file = None
        self._open_log()

        self._build_ui()
        self.connect()
        self._poll()
        self._redraw()

    # ------------------------------------------------------------------- UI
    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(12, 10, 12, 0))
        top.pack(fill="x")

        self.status_var = tk.StringVar(value="Verbinde …")
        ttk.Label(top, textvariable=self.status_var, font=("Segoe UI", 10)).pack(side="left")
        self.bin_var = tk.StringVar(value=self._bin_label(self.bin_interval))
        cb = ttk.Combobox(top, textvariable=self.bin_var, state="readonly", width=9,
                          values=[l for l, _ in self.BIN_OPTIONS])
        cb.pack(side="right", padx=(8, 0))
        ttk.Label(top, text="Bin:", ).pack(side="right")
        cb.bind("<<ComboboxSelected>>", self._on_bin_change)

        vals = ttk.Frame(self.root, padding=(12, 8))
        vals.pack(fill="x")
        self.v_rate = self._big_value(vals, "Rate (aktuelles Bin)")
        self.v_dose = self._big_value(vals, "Dosisrate")
        self.v_total = self._big_value(vals, "Gesamtimpulse")
        self.v_uptime = self._big_value(vals, "Gerätelaufzeit")

        self.canvas = tk.Canvas(self.root, background="white", highlightthickness=1,
                                highlightbackground="#cccccc")
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        self.canvas.bind("<Configure>", lambda e: self._redraw())

        bottom = ttk.Frame(self.root, padding=(12, 0, 12, 10))
        bottom.pack(fill="x")
        self.run_btn = ttk.Button(bottom, text="⏸ Messung pausieren", command=self._toggle_run)
        self.run_btn.pack(side="left")
        chk = ttk.Checkbutton(bottom, text="In CSV loggen", variable=self.log_on, command=self._toggle_log)
        chk.pack(side="left", padx=14)
        ttk.Label(bottom, text=self.log_path, foreground="#555555").pack(side="left")
        ttk.Button(bottom, text="Log-Ordner öffnen", command=self._open_folder).pack(side="right")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _big_value(self, parent, label):
        f = ttk.Frame(parent)
        f.pack(side="left", expand=True, fill="x", padx=4)
        ttk.Label(f, text=label, foreground="#555555").pack(anchor="w")
        v = ttk.Label(f, text="--", font=("Segoe UI", 20, "bold"))
        v.pack(anchor="w")
        return v

    def _bin_label(self, secs):
        for l, s in self.BIN_OPTIONS:
            if s == secs:
                return l
        return "%d s" % secs

    # --------------------------------------------------------------- Gerät
    def connect(self):
        try:
            self.handle, self.revision = find_counter()
            self.device_timer, self.total = read_state(self.handle)
            self.bin_start = time.time()
            self.bin_counts = self.total
            self.last_error = None
            self.status_var.set("● Verbunden – Board-Revision 0x%04X, %s" % (self.revision, DEVICE_NAME))
        except Exception as e:
            self.last_error = str(e)
            self.status_var.set("○ Nicht verbunden: %s" % e)

    def _poll(self):
        try:
            if self.handle is not None and self.running:
                timer, total = read_state(self.handle)
                self.device_timer, self.total = timer, total
                now = time.time()
                if total < self.bin_counts:          # Gerät-Reset erkannt
                    self.bin_start, self.bin_counts = now, total
                elif now - self.bin_start >= self.bin_interval:
                    dt = now - self.bin_start
                    cpm = (total - self.bin_counts) / dt * 60.0
                    self.history.append((self.bin_start + self.bin_interval, cpm))
                    self._log_row(self.bin_start + self.bin_interval, timer, total,
                                  total - self.bin_counts, cpm)
                    self.bin_start, self.bin_counts = now, total
                elapsed = time.time() - self.bin_start
                self.live_cpm = (total - self.bin_counts) / elapsed * 60.0 if elapsed > 0.5 else 0.0
            elif self.handle is None:
                self._retry_connect()
        except Exception as e:
            # Gerät möglicherweise getrennt -> Verbindung schließen und später erneut versuchen
            if self.handle is not None:
                try:
                    kernel32.CloseHandle(self.handle)
                except Exception:
                    pass
                self.handle = None
            self.last_error = str(e)
            self.status_var.set("○ Gerät nicht erreichbar – neuer Versuch in 5 s")
        self.root.after(POLL_MS, self._poll)

    def _retry_connect(self):
        try:
            self.connect()
        except Exception:
            pass
        self.root.after(5000, self._retry_connect)

    # ------------------------------------------------------------------ CSV
    def _open_log(self):
        if self.log_on.get() and self.log_file is None:
            try:
                new = not os.path.exists(self.log_path) or os.path.getsize(self.log_path) == 0
                self.log_file = open(self.log_path, 'a', newline='', encoding='utf-8')
                self.w = csv.writer(self.log_file)
                if new:
                    self.w.writerow(["zeit", "geraete_uptime_s", "gesamt_impulse", "delta", "cpm", "usv_h"])
                    self.log_file.flush()
            except Exception as e:
                messagebox.showwarning("Logging", "CSV-Log konnte nicht geöffnet werden:\n%s" % e)

    def _close_log(self):
        if self.log_file is not None:
            try:
                self.log_file.close()
            except Exception:
                pass
            self.log_file = None

    def _toggle_log(self):
        if self.log_on.get():
            self._open_log()
        else:
            self._close_log()

    def _log_row(self, ts, timer, total, delta, cpm):
        if self.log_file is None:
            return
        try:
            self.w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)),
                             int(timer / 1000), total, delta,
                             round(cpm, 2), round(cpm / CPM_PER_USVH, 4)])
            self.log_file.flush()
        except Exception:
            pass

    # -------------------------------------------------------------- Aktionen
    def _toggle_run(self):
        self.running = not self.running
        self.run_btn.config(text="▶ Messung fortsetzen" if not self.running else "⏸ Messung pausieren")
        if self.running and self.handle is not None:
            self.bin_start = time.time()
            self.bin_counts = self.total

    def _on_bin_change(self, _evt=None):
        sel = self.bin_var.get()
        for l, s in self.BIN_OPTIONS:
            if l == sel:
                self.bin_interval = s
        if self.handle is not None:
            self.bin_start = time.time()
            self.bin_counts = self.total

    def _open_folder(self):
        try:
            os.startfile(app_dir())
        except Exception:
            pass

    def _on_close(self):
        self._close_log()
        if self.handle is not None:
            try:
                kernel32.CloseHandle(self.handle)
            except Exception:
                pass
        self.root.destroy()

    # --------------------------------------------------------------- Plotten
    def _redraw(self):
        c = self.canvas
        c.delete("all")
        W = c.winfo_width(); H = c.winfo_height()
        if W < 100 or H < 100:
            self.root.after(200, self._redraw)
            return
        L, R, T, B = 58, 66, 26, 34
        pw, ph = W - L - R, H - T - B

        now = time.time()
        pts = list(self.history)
        first = pts[0][0] if pts else now - 60
        t1 = pts[-1][0] if pts else now
        span = t1 - first
        MAX_SPAN = 6 * 3600
        t0 = t1 - MAX_SPAN if span > MAX_SPAN else first - 2
        if t1 <= t0:
            t1 = t0 + 1

        values = [v for _, v in pts]
        if self.handle is not None and self.running:
            values.append(self.live_cpm)
        ymax = max(values) if values else 1.0
        ymax = max(ymax * 1.15, 2.0)
        step = self._nice_step(ymax)
        ymax = math.ceil(ymax / step) * step
        if ymax <= 0:
            ymax = step

        def X(ts): return L + (ts - t0) / (t1 - t0) * pw
        def Y(v): return T + ph - (v / ymax) * ph

        # horizontale Gitterlinien + Achsenbeschriftung
        v = 0.0
        while v <= ymax + 1e-9:
            y = Y(v)
            c.create_line(L, y, L + pw, y, fill="#e4e4e4")
            c.create_line(L - 4, y, L, y, fill="#888888")
            c.create_text(L - 8, y, text=("%g" % v), anchor="e", fill="#333333", font=("Segoe UI", 9))
            usv = v / CPM_PER_USVH
            usv_s = ("%.3f" % usv) if usv < 0.1 else ("%.2f" % usv)
            c.create_text(L + pw + 8, y, text=usv_s, anchor="w", fill="#333333", font=("Segoe UI", 9))
            v += step
        c.create_text(L + pw / 2, T - 12, text="Zählrate über der Zeit", font=("Segoe UI", 11, "bold"))
        c.create_text(L - 30, T + 6, text="CPM", font=("Segoe UI", 9, "italic"), anchor="e")
        c.create_text(L + pw + 30, T + 6, text="µSv/h", font=("Segoe UI", 9, "italic"), anchor="w")

        # vertikale Zeitgitterlinien
        for ts in self._time_ticks(t0, t1):
            x = X(ts)
            c.create_line(x, T, x, T + ph, fill="#eeeeee")
            c.create_line(x, T + ph, x, T + ph + 4, fill="#888888")
            c.create_text(x, T + ph + 16, text=time.strftime("%H:%M", time.localtime(ts)),
                          fill="#333333", font=("Segoe UI", 9))

        # Rahmen
        c.create_rectangle(L, T, L + pw, T + ph, outline="#888888")

        # Kurve
        if pts:
            xy = [X(ts) for ts, _ in pts]
            yy = [Y(vv) for _, vv in pts]
            flat = []
            for x, y in zip(xy, yy):
                flat.extend([x, y])
            c.create_line(*flat, fill="#1565c0", width=2, smooth=False)
            # aktueller (noch laufender) Bin als gestrichelte Fortsetzung
            if self.handle is not None and self.running and self.live_cpm > 0:
                lx, ly = X(now), Y(self.live_cpm)
                c.create_line(xy[-1], yy[-1], lx, ly, fill="#1565c0", width=1, dash=(4, 3))
                c.create_oval(lx - 3, ly - 3, lx + 3, ly + 3, fill="#c62828", outline="")
        else:
            c.create_text(L + pw / 2, T + ph / 2,
                          text="Warte auf erste Messdaten …\n(erster Stützpunkt nach %s)" % self._bin_label(self.bin_interval),
                          fill="#888888", font=("Segoe UI", 11))

        self._update_values()
        self.root.after(1000, self._redraw)

    def _nice_step(self, ymax):
        raw = ymax / 5.0
        mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
        for m in (1, 2, 5, 10):
            if raw <= m * mag:
                return m * mag
        return 10 * mag

    def _time_ticks(self, t0, t1):
        span = t1 - t0
        steps = [60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400]
        step = next((s for s in steps if span / s <= 7), steps[-1])
        first = math.ceil(t0 / step) * step
        return [first + i * step for i in range(int(span / step) + 2)]

    def _update_values(self):
        if self.handle is None:
            self.v_rate.config(text="--"); self.v_dose.config(text="--")
            self.v_total.config(text="--"); self.v_uptime.config(text="--")
            return
        cpm = self.live_cpm if self.running else (self.history[-1][1] if self.history else 0.0)
        self.v_rate.config(text="%.1f" % cpm)
        self.v_dose.config(text="%.3f µSv/h" % (cpm / CPM_PER_USVH))
        self.v_total.config(text="{:,}".format(self.total).replace(",", "."))
        self.v_uptime.config(text="%.1f h" % (self.device_timer / 3600000.0))


def main():
    bin_interval = 60
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--bin" and i + 1 < len(args):
            try:
                bin_interval = max(5, int(args[i + 1]))
            except ValueError:
                pass
            i += 2
        else:
            i += 1
    root = tk.Tk()
    try:
        style = ttk.Style(root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    App(root, bin_interval)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(os.path.join(app_dir(), "geiger_error.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + traceback.format_exc() + "\n")
        raise
