# CU062 · Umsetzung im exklusiven Fenster

1. **Ziel.** Ein Fehlerbyte für die Maschinenrechte. Ein vollständiges Abbruchpaar je Vorgang, keine neue STEP-Flanke oder verspätete Abschaltung nach Widerruf.
2. **Abgenommen.** [Main a94360eb](../tasks/Task0032-cu057-x45.md) mit #2867/#1303/#1823. Start auf d7744563c9b05c5b1ebf31c52611b945d1fede8a. Der Unterschied umfasst nur acht Koordinationsdateien im Markdown-Format. Firmwarebaum 19ef867ac85969d11daa37a9eeb83381ed12d8e9.
3. **Stand.** [Vorher-Patch](CU-062-window.md) auf dem Startstand erneut ausgeführt. SHA-256 und Eingabedigest stimmen. 412 Beobachtungen einschließlich der Fehler entsprechen dem Vorher-Protokoll. Kein Kandidatenbild qualifiziert.
4. **Weiter.** Umsetzung auf cleanup/CU-062-machine-fault, Migration der Quell- und Layoutprüfungen, dann vollständige PR-Prüfung. Das [Schreibfenster](CU-062-window.md) gilt bis zur Übergabe und Prüfung durch 0032. R03 und R05 bleiben zurückgestellt. Nur 0032 integriert.
