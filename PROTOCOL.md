# HID-Protokoll des Radioactive@Home-Zählers (Board V2.x, „GRS“)

## Identifikation

- USB: `VID_16C0` / `PID_05DF`, USB-Release-Nummer = Board-Revision
  (z. B. `0x0251` = Board V2.51)
- Produktstring enthält `radioactiveathome` (z. B. „radioactiveathome.org GRS“)
  – die VID/PID werden auch von anderen Geräten (z. B. USB-Relais) verwendet,
  deshalb sollte zusätzlich der Produktstring geprüft werden.
- HID: Usage-Page `0xFF00` (vendor-defined), Usage `0x0001`
- Keine Input-/Output-Reports; Daten ausschließlich über **Feature-Reports**
  (129 Byte: 1 Byte Report-ID + 128 Byte Nutzdaten)

## Feature-Report-Layout (ID 0 … 31, alle enthalten denselben Stand)

| Offset | Größe | Bedeutung |
|---|---|---|
| 0 | 1 | Report-ID (0–31) |
| 1–4 | 4 (uint32 LE) | Laufzeit des Zählers in **Millisekunden** (eigener Timer, läuft ~0,13 % langsam) |
| 5–8 | 4 (uint32 LE) | **Kumulierte Röhrenimpulse** seit Power-On |
| 9–128 | – | 0 (reserviert) |

Das Gerät sendet von selbst keine Reports (kein Input-Report-Stream); der Host
ruft per `HidD_GetFeature` ab. Empfehlung: 1-Hz-Abfrage. Da der Zähler keinen
echten Zeitstempel mitliefert, baut der Host die Zeitfenster („Bins“) aus der
eigenen Systemuhr und Differenzen des Impulszählers.

## Auslesen unter Windows (ohne Zusatzbibliotheken)

1. HID-GUID über `HidD_GetHidGuid` ermitteln
2. Alle HID-Schnittstellen enumerieren (`SetupDiGetClassDevs` +
   `SetupDiEnumDeviceInterfaces` + `SetupDiGetDeviceInterfaceDetail`;
   im Detail-Buffer muss `cbSize = 8` stehen!)
3. Gerät per `CreateFileW` öffnen und mit `HidD_GetAttributes` auf
   VID/PID prüfen
4. `HidD_GetFeature(handle, buf, 129)` mit `buf[0] = 0` aufrufen

Siehe `src/geiger_rah.py` (Minimalbeispiel) bzw. `src/geiger_app.py` (komplette Implementierung).

## Umrechnung

```
Rate [CPM]   = ΔImpulse / ΔZeit [s] * 60
Dosisrate    = CPM / 171.232876   [µSv/h]   (Projektfaktor)
```

## Quellen

- radioactiveathome.org (Projekt, Hardware: „Projekt neuer Detektor“, Design Szopler)
- Yarrow-Projekt-Doku zu Radioactive@Home-Zählern
  (github.com/alplix/yarrow, `docs/radioactive-at-home.md`) – dort ist das
  Layout ebenfalls verifiziert (Board 2.51)
