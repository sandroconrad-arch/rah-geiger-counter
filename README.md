# Rah Geiger Counter – Windows-Tools für DIY-Geigerzähler (Radioactive@Home)

[Deutsch](#deutsch) | [English](#english)

---

## Deutsch

Tools zum Auslesen des selbstgebauten Geigerzählers aus dem
[Radioactive@Home](http://radioactiveathome.org)-Projekt (Board V2.x, „GRS“,
ATmega88 mit V-USB, USB-ID `16C0:05DF`). Der Zähler liefert seine Daten über
**HID-Feature-Reports** (kein virtueller COM-Port).

### Inhalt

| Datei | Beschreibung |
|---|---|
| `src/geiger_app.py` | Windows-GUI-App: Live-Anzeige (CPM, µSv/h), Graph über der Zeit, CSV-Logging |
| `src/geiger_rah.py` | Kommandozeilen-Ausleser (Einmalmessung oder Dauerlogging) |
| `PROTOCOL.md` | Details zum HID-Protokoll des Zählers |
| `BUILD.md` | Anleitung, um die EXE selbst zu bauen |

### GUI-App

Einfach `src/geiger_app.py` mit Python 3 (inkl. tkinter) starten oder die
fertige EXE bauen (`BUILD.md`):

```
python src/geiger_app.py
```

Funktionen:
- automatische Geräte-Erkennung und Reconnect
- Anzeige: aktuelle Rate (CPM), Dosisrate (µSv/h), Gesamtimpulse, Gerätelaufzeit
- Graph „Zählrate über der Zeit“ (CPM links, µSv/h rechts)
- CSV-Logging (`geiger_log.csv` neben der EX/ beim Skript): Zeitstempel, Uptime,
  Gesamtzähler, Delta, CPM, µSv/h
- Bin-Größe wählbar (30 s / 1 min / 5 min / 15 min), Pause-Funktion

### CLI

```
python src/geiger_rah.py 60        # 60 s messen, dann CPM/µSv/h
python src/geiger_rah.py --log 60  # dauerhaft loggen (Strg+C beendet)
```

### Kalibrierung

Der im Projekt verwendete Faktor: **171,232876 CPM ≙ 1 µSv/h**
(Projekt-eigener Kalibrierfaktor; Röhrentyp SBM-20/STS-5/BOB-33A,
Totzeit ≈ 190 µs – bei Hintergrundraten vernachlässigbar).

### Danksagung

Hardware und Projektidee stammen vom
[Radioactive@Home](http://radioactiveathome.org)-Projekt (Detektor-Design: Szopler).
Dieses Repository enthält nur Auslese-Software für dieses Gerät.

---

## English

Tools for reading out the home-built Geiger counter from the
[Radioactive@Home](http://radioactiveathome.org) project (board V2.x, “GRS”,
ATmega88 with V-USB, USB ID `16C0:05DF`). The counter exposes its data via
**HID feature reports** (no virtual COM port).

### What's inside

| File | Description |
|---|---|
| `src/geiger_app.py` | Windows GUI app: live readout (CPM, µSv/h), plot over time, CSV logging |
| `src/geiger_rah.py` | Command-line reader (single measurement or continuous logging) |
| `PROTOCOL.md` | Details about the counter's HID protocol |
| `BUILD.md` | How to build the Windows EXE yourself |

### Quick start

```
python src/geiger_app.py          # GUI
python src/geiger_rah.py 60       # CLI: measure for 60 s
```

### Calibration

Project factor: **171.232876 CPM ≙ 1 µSv/h** (tube types SBM-20/STS-5/BOB-33A,
dead time ≈ 190 µs – negligible at background rates).

### Acknowledgements

Hardware and project concept belong to the
[Radioactive@Home](http://radioactiveathome.org) project (detector design by Szopler).
This repository only contains readout software for that device.

---

## License

MIT – see [LICENSE](LICENSE).
