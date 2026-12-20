#!/usr/bin/env python3
"""Liest einen Radioactive@Home-DIY-Geigerzaehler (V2.x, VID_16C0&PID_05DF) aus.

Das Geraet liefert 129-Byte-HID-Feature-Reports:
  Byte 0    : Report-ID
  Byte 1..4 : eigene Laufzeit in ms (32-Bit little-endian)
  Byte 5..8 : kumulierte Roehlpulszaehler (32-Bit little-endian)

Kalibrierung (Projektfaktor): 171.232876 CPM  <->  1 µSv/h

Verwendung:
  python geiger_rah.py            # 60 s Messung, dann CPM/µSv/h ausgeben
  python geiger_rah.py 300        # 300 s Messung
  python geiger_rah.py --log 60   # dauerhaft: alle 60 s eine Zeile an geiger_log.csv haengen
"""
import sys, time, csv, os
import ctypes
from ctypes import wintypes, Structure, byref, create_string_buffer, sizeof, c_char_p, POINTER, c_void_p, c_ubyte

kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
hid = ctypes.WinDLL('hid', use_last_error=True)

class GUID(Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", c_ubyte*8)]
class SP_DEVICE_INTERFACE_DATA(Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wintypes.DWORD), ("Reserved", c_void_p)]
class HIDD_ATTRIBUTES(Structure):
    _fields_ = [("Size", wintypes.ULONG), ("VendorID", wintypes.USHORT), ("ProductID", wintypes.USHORT), ("VersionNumber", wintypes.USHORT)]

kernel32.CreateFileW.argtypes = [c_char_p, wintypes.DWORD, wintypes.DWORD, c_void_p, wintypes.DWORD, wintypes.DWORD, c_void_p]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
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

CPM_PER_USVH = 171.232876  # Projektfaktor Radioactive@Home

def open_counter():
    """Oeffnet den Geigerzaehler und gibt den Handle zurueck."""
    g = GUID(); hid.HidD_GetHidGuid(byref(g))
    hdev = setupapi.SetupDiGetClassDevsW(byref(g), None, None, 0x12)
    ifd = SP_DEVICE_INTERFACE_DATA(); ifd.cbSize = sizeof(ifd)
    i = 0
    while setupapi.SetupDiEnumDeviceInterfaces(hdev, None, byref(g), i, byref(ifd)):
        needed = wintypes.DWORD(0)
        setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, byref(ifd), None, 0, byref(needed), None)
        buf = create_string_buffer(needed.value if needed.value else 1024)
        ctypes.cast(buf, POINTER(SP_DEVICE_INTERFACE_DATA)).contents.cbSize = sizeof(SP_DEVICE_INTERFACE_DATA)
        ctypes.cast(buf, POINTER(wintypes.DWORD))[0] = 8  # cbSize des Detail-Structs
        if setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, byref(ifd), buf, needed, None, None):
            path = ctypes.cast(ctypes.addressof(buf)+4, wintypes.LPWSTR).value
            h = kernel32.CreateFileW(path.encode('utf-16-le'), 0xC0000000, 0x3, None, 3, 0x80, None)
            if h != -1 and h is not None:
                attr = HIDD_ATTRIBUTES(); attr.Size = sizeof(attr)
                if hid.HidD_GetAttributes(h, byref(attr)) and attr.VendorID == 0x16C0 and attr.ProductID == 0x05DF:
                    return h, attr.VersionNumber
                kernel32.CloseHandle(h)
        i += 1
    raise RuntimeError("Kein Radioactive@Home-Gaehlerzähler (16C0:05DF) gefunden.")

def read_state(h):
    """Liest Feature-Report ID 0: (laufzeit_ms, zaehler)."""
    buf = create_string_buffer(129); buf[0] = 0
    if not hid.HidD_GetFeature(h, buf, 129):
        raise RuntimeError("Feature-Report konnte nicht gelesen werden.")
    d = buf.raw
    timer = int.from_bytes(d[1:5], 'little')
    counter = int.from_bytes(d[5:9], 'little')
    return timer, counter

def main():
    args = sys.argv[1:]
    h, rev = open_counter()
    print("Geraet geoeffnet: Radioactive@Home Geigerzaehler, Board-Revision 0x%04X" % rev)
    timer, c0 = read_state(h)
    print("Laufzeit: %.1f h | Gesamtzaehler: %d" % (timer/3600000, c0))

    if args and args[0] == '--log':
        interval = float(args[1]) if len(args) > 1 else 60.0
        logfile = 'geiger_log.csv'
        new = not os.path.exists(logfile)
        print("Logging alle %.0f s nach %s  (Strg+C zum Beenden)" % (interval, logfile))
        with open(logfile, 'a', newline='') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['zeit', 'uptime_s', 'counter', 'delta_counts', 'cpm', 'usvh'])
            prev_t, prev_c = timer, c0
            try:
                while True:
                    time.sleep(interval)
                    timer, c = read_state(h)
                    dt = (timer - prev_t) / 1000.0
                    dc = c - prev_c
                    if dt > 0 and dc >= 0:
                        cpm = dc / dt * 60.0
                        print("%s  +%.0f Counts in %5.1f s -> %6.2f CPM = %.3f µSv/h" %
                              (time.strftime('%Y-%m-%d %H:%M:%S'), dc, dt, cpm, cpm/CPM_PER_USVH))
                        w.writerow([time.strftime('%Y-%m-%d %H:%M:%S'), timer/1000.0, c, dc, round(cpm, 2), round(cpm/CPM_PER_USVH, 4)])
                        f.flush()
                    prev_t, prev_c = timer, c
            except KeyboardInterrupt:
                print("\nBeendet.")
    else:
        duration = float(args[0]) if args else 60.0
        print("Messe %.0f s ..." % duration)
        t0 = time.time()
        time.sleep(duration)
        timer, c1 = read_state(h)
        dt = time.time() - t0
        dc = c1 - c0
        cpm = dc / dt * 60.0
        print()
        print("=== Ergebnis ===")
        print("Messdauer        : %.1f s" % dt)
        print("Pulse            : +%d" % dc)
        print("Rate             : %.2f CPM (%.3f cps)" % (cpm, cpm/60))
        print("Dosisrate        : %.3f µSv/h  (Faktor %.3f CPM pro µSv/h)" % (cpm/CPM_PER_USVH, CPM_PER_USVH))
        print("Gesamtzaehler    : %d Pulse, Laufzeit %.2f h" % (c1, timer/3600000))
    kernel32.CloseHandle(h)

if __name__ == '__main__':
    main()
