# CU062 · Umsetzung im exklusiven Fenster

1. **Ziel.** Ein Fehlerbyte für die Maschinenrechte. Ein vollständiges Abbruchpaar je Vorgang, keine neue STEP-Flanke oder verspätete Abschaltung nach Widerruf.
2. **Abgenommen.** 0032 hat [#276](https://github.com/Nibbels/Repetier-Firmware/pull/276) im Entwicklungszweig auf [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e) integriert. [Geprüfte Revisionen, Speicher und Laufzeiten](../tasks/Task0032-cu062-stack.md).
3. **Stand.** Die 412 migrierten Fälle, 76 zusätzlichen Modellfälle, Zustandsprüfungen und [Transportvergleiche](../tasks/Task0032-transport-cut.md) sind bestanden. Die [Ausgangsbasis](../tasks/Task0032-cu057-x45.md) bleibt separat belegt.
4. **Weiter.** Das [Schreibfenster](CU-062-window.md) ist geschlossen. Gemeinsame Lastprüfung und Hardwareabnahme bleiben offen.

## Übergaben am Terminalbyte

| Eintritt | Auswirkung auf Bewegung und Ausgänge | Weitere Übernahme |
|---|---|---|
| Gesund → Mechanik bereit | Stopp, Heizleistung und E gesperrt. Nur ein geprüfter Z-Auftrag auf bereits bereitem Motor. | Bei geschützter Publikation aktiv, bei Ende oder Ablehnung verbraucht. Nur der ungestörte Abschluss darf abschalten. |
| Gesund oder Mechanik → Settings | Settings-Diagnose einmal. Sperre, Queues und Direct sofort im Vordergrund bereinigen. Keine neue STEP-Flanke, kein Enable-Wechsel. | Ein späterer Terminalgrund erhält das Protokoll ohne zweite Bereinigung. |
| Timer1 → MotionPending | Sofort sperren. Unterbrochene Schreiber dürfen keine neue Arbeit publizieren. | Vordergrund bereinigt einmal zu MotionDisposed. Thermal darf die ausstehende Bereinigung übernehmen. |
| Transport, Diagnosemedium oder HeatWait | Vollabbruch am sicheren Vordergrundpunkt. Ein überholter Wait hat kein Übernahmerecht. | Thermal hat Vorrang. Ein bereits entsorgter Auftrag bleibt entsorgt. |
| Bestätigtes Thermal | Vollabbruch und eigene Diagnose. Keine Normalfreigabe. | Bis zum bewussten Neustart. |

Das Maschinengate umfasst jedes Fehlerbyte ungleich null. Die restriktiven Host-, Anzeige- und Neustartrechte behalten die bisherigen sechs Terminalgründe. Die Settings-I/O-Sperre schützt separat vor einem erneuten Zugriff. Sie ist kein zweiter Bewegungsschalter.

## Nachvollziehen

`python3 -B tests/cu062-machine-fault.py` führt pro Boardprofil 41 Aufrufpfade aus vorbereiteten Zuständen, 29 erzwungene Übernahmen und 33 absichtlich blockierte TX-Fälle aus. Dazu kommen je 19 erzwungene Unterbrechungen einschließlich Warmup, beider Repeat-Hälften, Nachfolger, Direct und später Motion-Meldung. Der Settings-Fehler im laufenden Rückzug bleibt ein Modellfall. Der kombinierte Test prüft die Flanken und Enables am simulierten Ausgang. Er liefert keine Zeitgrenze an Hardware.

Nur vollständig in TX angenommene Zeilen zählen. Normaler Stop und Terminalmeldung teilen den Fortschritt bis zur gesunden Rückkehr nach Idle. Ein danach unabhängiger Abbruch hat einen neuen Auftrag. Die [Transportmessung](../tasks/Task0032-transport-cut.md) trennt RX-Flag, Übernahme, geschützte Abschaltung und Timer1-Rücksprung. Historische Vorlagen für frühere Firmwarestände bleiben ihrem jeweiligen Quellstand zugeordnet.
