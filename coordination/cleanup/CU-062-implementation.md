# CU062 · Umsetzung im exklusiven Fenster

1. **Ziel.** Ein Fehlerbyte für die Maschinenrechte. Ein vollständiges Abbruchpaar je Vorgang, keine neue STEP-Flanke oder verspätete Abschaltung nach Widerruf.
2. **Abgenommen.** [Main a94360eb](../tasks/Task0032-cu057-x45.md) mit #2867/#1303/#1823. Start auf d7744563c9b05c5b1ebf31c52611b945d1fede8a. Der Unterschied umfasst nur acht Koordinationsdateien im Markdown-Format. Firmwarebaum 19ef867ac85969d11daa37a9eeb83381ed12d8e9.
3. **Stand.** Isolierter Branch `cleanup/CU-062-machine-fault`. Vorgänger und 412 Beobachtungen lokal reproduziert. Kandidat mit einem Fehlerbyte, geschütztem Rückzug und gemeinsamem Abbruchcursor. Die 412 migrierten Fälle und 76 zusätzlichen Modellfälle bestehen lokal. Die bindenden Bildnachweise und exakten Revisionen gehören in den PR.
4. **Weiter.** Alle drei Prüfungen und die konkreten AVR-Bilder auswerten. Nur 0032 integriert und prüft den exakten Main. Das [Schreibfenster](CU-062-window.md) bleibt bis dahin reserviert. R03 und R05 bleiben zurückgestellt.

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
