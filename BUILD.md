# Die Windows-EXE selbst bauen

Die App braucht keine zusätzlichen Python-Pakete (nur `ctypes` + `tkinter`,
beides in der Standard-Python-Installation enthalten). Gebaut wird mit
[PyInstaller](https://pyinstaller.org).

## Voraussetzungen

- Windows 10/11 (64 Bit)
- Python 3.10+ (empfohlen 3.11–3.13)

## Schritte

```bat
python -m venv buildenv
buildenv\Scripts\pip install pyinstaller
buildenv\Scripts\pyinstaller --onefile --noconsole --name Geigerzaehler src\geiger_app.py
```

Das Ergebnis liegt unter `dist\Geigerzaehler.exe` (≈ 11 MB, benötigt kein
Python auf dem Zielrechner).

## Hinweise

- **SmartScreen:** Die unsignierte EXE kann von Windows SmartScreen gemeldet
  werden („Weitere Informationen → Trotzdem ausführen“). Selbst bauen oder den
  Quellcode prüfen ist die bessere Alternative.
- **Einzelinstanz:** Das Programm legt eine globale Mutex an; eine zweite
  Instanz wird mit Hinweis beendet.
- **Log-Datei:** `geiger_log.csv` wird neben der EXE geschrieben (beim Skript-
  start neben `geiger_app.py`). Beim Verschieben der EXE wandert das Log mit.
- **Antiviren-Software:** PyInstaller-Onefile-Builds werden gelegentlich
  fälschlich gemeldet; Quelle ansehen und ggf. ausnehmen.
