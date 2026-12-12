# CU-070 X45 / Task0043 — geprüfte Komposition

Stand: 2026-12-11. Gezielt geprüfte gemeinsame Quelle für den serialisierten Integrator 0032/0039; kein Produktionsmerge.

## Exakte Quellen

- CU070 / PR260: `60232eb5c3197d85974d5314ce7b214894c65c26`.
- Task0043 / PR259: `ac98584c58f01c7ca5dfd781bad63c51c4f6c9dc`.
- Main: `da643a555e496a18c63710b15b657df278cd1513`, bereits Vorfahr von Task0043.
- Gemeinsame Basis: `4b134fa487b91a573a19bdc4d84b9b2c13b38e96`; Main seit dieser Basis ändert nur eine separate Koordinationsdatei, keine Produktion.
- Mechanischer Review-Tree mit Konflikten: `c6688120e5f3ad14db44e2c14a4817a525d3a5ae`.
- Aufgelöster und gezielt geprüfter Review-Tree: `9c5e2f92dbbb3f5c747aa0c83e1b8d59707ec0de`.

Der letzte Tree bezeichnet die separate Prüfkopie, keinen veröffentlichten Integrationscommit. Der ursprüngliche Arbeitsbaum, Index, Branches und Refs wurden durch die Kompositionsprüfung nicht geändert.

## Genau drei Konfliktauflösungen

| Datei | Gemeinsames Ergebnis | Aufgelöster Git-Blob |
|---|---|---|
| `Repetier/Communication.cpp` | Sowohl CU070-Löschung von `tWarning` als auch 0043-Löschung von `tSenseOffsetDisabled` erhalten; der Konfliktblock entfällt vollständig. | `21d40b2ea8ea8ff0dbb2e628a13c870f82914f5f` |
| `Repetier/Communication.h` | Beide zugehörigen Deklarationen ebenfalls entfernen. | `5c22a89ec5fa63ed59f025e7a3a1c5cc0f1427fb` |
| `tests/eeprom-storage.py` | Gemeinsamer Ausdruck: `selection + section("Field at(", "bool saveLive(")`; alle weiteren vereinigten Extraktionen beider Seiten erhalten. | `ea2052aa2fb7588cee8b35ea42fe5cdfadfa573b` |

Vor dem Fixieren des Review-Trees geprüft: ausschließlich diese drei Dateien weichen vom mechanischen Tree ab. Keine zusätzliche funktionale Korrektur war erforderlich.

## Entscheidende Erhaltungsregeln

- **Gemeinsame Fläche:** 16 Dateien, davon 10 Produktion und 6 Fixtures. Die übrigen 13 gemeinsamen Dateien vereinigt Git textuell; eine ganze Dateiseite zu übernehmen würde unabhängige Änderungen verlieren.
- **EEPROM-Domänen:** 0043 behält P7500, positive Auswahlvalidierung und `ReservedSenseOffsetAutoStart` ohne Patch-Feld. CU070 behält im separaten Lighting-Block `F_RF_FET3_MODE`: CaseFan 0=Auto/1=Off; Zubehör weiterhin 0=Off/1=On. Adressen und Blocklängen nicht gegeneinander austauschen.
- **Vollständiges Laden:** 0043s gesperrtes `revokeObservationLocked`, `finishMotion`/`expectOffsetLocked` und abschließendes gesperrtes `beginSenseOffsetSelection`/Admission erhalten. CU070s `CaseFan::initialize()` bleibt im `!startup`-Block zwischen den beiden Accessory-Initialisierungen; die Selection folgt diesem Block.
- **M206:** Snapshot und GPIO-/timerfreies `restoreEnabled` nach Lighting-Publikation erhalten. Andere Lighting-Felder dürfen den flüchtigen Fanmodus nicht überschreiben. Das CaseFan-Feld bleibt host-read-only; die 0043-Auswahlinitialisierung gehört zum vollständigen Laden, nicht zum partiellen Host-Edit.
- **Temperatur:** 0043s Frischeprüfung vor Überschreiben des alten Zeitstempels und Observation-Revoke bei Safety-/Target-/PID-Änderungen erhalten. Zusätzlich CU070s `overrideOutput(true)` im Fehlerlauf und `enabled()`-Gate beim Hotend-Autotune erhalten; Fehlerkühlung verändert den Fanmodus nicht.
- **UI:** 0043s positive SenseOffset-Schritte, Offset-Publication-Grenze und `%sM` mit `^`/`@` plus P erhalten. CU070s X45-Aktion und `%oc` mit Auto/Off ergänzen diesen Stand. Keine frühere SenseOffset-Off-/Wrap-Auswahl zurückholen.
- **Fixtures:** Tatsächlichen 0043-SenseOffset-Owner, `InterruptProtectedBlock` und extrahierte `Printer::beginSenseOffsetSelection` mit CU070s M206-/Store-/RestoreDefaults-Extraktionen und Lighting-Apply-Snippet vereinen. CU037 behält Controller-Assertions nach Getter-Retirement und 0043s Thermal-Seams.
- **Feldinventur:** Auch die nur auf 0043 geänderte `eeprom-zones.cpp` übernehmen: 0x09C7 ist kein internes Patch-Feld mehr. Feldzahlen und Width-Digest nicht auf CU070-Basis zurücksetzen.

## Tatsächlich ausgeführte gezielte Prüfungen

| Vorhandene Suite auf dem aufgelösten Review-Tree | Ergebnis |
|---|---|
| `communication-format.py`, UBSan aktiviert | **PASS, Exit 0**; Goldens und vorhandene Inventur, 134 Identifier. |
| `eeprom-storage.py` | **PASS, Exit 0**; alle 8 bisherigen Board-/Cutoff-Konfigurationen; ursprüngliche 145190/151382 Cut-/Torn-/Bitflip-Fälle für 1/2 Tools erhalten. |
| `eeprom-protocol.py` | **PASS, Exit 0**; alle 4 Profile, exakte M205-Felder und tatsächlicher CaseFan-Modus/Timer beim M206-Edit anderer Anschlüsse. |

Der erste Formatteraufruf endete vor dem Replay wegen fehlender Git-Inventur im reinen Tree-Export. Ein eigener Index der separaten Prüfkopie ermöglichte unveränderte `git ls-files`/`git grep`-Prüfung; die Wiederholung bestand. Dafür wurde kein Test- oder Produktionscode geändert. Rohlogs bleiben außerhalb Git.

## Abnahmegrenze

Diese Hostnachweise qualifizieren die benannten Kompositionspfade. Sie ersetzen weder eine Gesamt-CI noch die Abnahme gemeinsamer AVR-Images, Ressourcen und Timing-/IRQ-Nachweise. Produktionsintegration und genaue gemeinsame Image-Abnahme bleiben bei 0032/0039; keine Hardware-, Flash- oder Releasefreigabe.
