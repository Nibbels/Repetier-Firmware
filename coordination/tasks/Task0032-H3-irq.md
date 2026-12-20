# Task0032 · Timer1-Eigenzeit und Interruptkosten

## Einordnung für Punkt 5

Die Zeile `separateThroughputEvidence` im [P0-Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/5cc702ee69c6d565bbd2a21b0ac8667c643df2d4/tools/task0034/p0-release-gate.py) ist ein historischer Strukturvergleich. Sie verlangt unter anderem 25 ungelöste Schleifenkomponenten in der einfachen Timer1-Analyse und 54 bzw. 68 Takte im UDRE-Vektor. Die Zahlen 25 bzw. nun 116 **zählen Komponenten**. Sie sind weder Taktangaben noch ein Nachweis realer Verarbeitung mit 20.000 B/s. Die Lastprüfung H2 bleibt separat. Der ursprüngliche Freigabeprüfer bleibt unverändert.

## Verfahren und Abnahme

[Zusatzprüfung](../../tools/task0032-h3-irq.py) · [Ablauf](../../.github/workflows/task0032-ew-irq.yml) · [GitHub-Lauf mit #2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579336748).

Die neue Rechnung teilt den aus dem AVR-Programm gewonnenen Kontrollflussgraphen, die Taktkostentabelle und die Annahmen zu Schleifenzählern mit der regulären Prüfung. Sie prüft die Auswertung mit einem zweiten Algorithmus. Die überlieferten Zählergrenzen selbst, die Vollständigkeit des Graphen und die elektrische Wirkung bleiben Voraussetzungen.

1. Abgleich von Archiv, Commit, ELF, gebundenen Quelleinheiten und den gemeinsamen Feldern beider Interruptberichte. Nur regulär bestandene Firmware-Archive werden akzeptiert.
2. Im Timer1-Graphen werden 116 zyklische Komponenten identifiziert. Nach dem Auftrennen der zwei äußeren Wiederholungen im Direktpfad erscheinen 14 zuvor darin enthaltene Schleifen separat. Die 130 Rücksprunggrenzen müssen einzeln und vollständig zu den Kontexten passen. Kein weiterer Zyklus darf übrig bleiben.
3. Der Prüfer expandiert von der Vektorauswahl an jedes erreichbare Paar aus äußerer Wiederholung und innerem Zähler. Die Rückwärtsrechnung ab RETI verwirft Pfadenden, die nur einen verbotenen weiteren Rücksprung zuließen. Für jeden Zustand werden die längste Eigenzeit, die Summe der gesperrten Eigenzeit und die längste interne Lücke bis zu einer möglichen Interruptauswahl ermittelt. Die jeweiligen Maxima können aus verschiedenen Pfaden stammen.
4. PWM und UDRE werden in umgekehrter Reihenfolge über die möglichen Ereignismengen gerechnet. Alle 16 Kombinationen aus Heizphase, Kompensation, ADC-Veröffentlichung und Tastenabfrage sowie die beiden UDRE-Pfade müssen die regulären Tabellen reproduzieren.
5. Zehn Änderungen pro Board müssen auffallen. Drei verfälschen die Schleifennachweise, drei verkürzen die Timer1-Grenzen, zwei verändern die PWM-Klassen und zwei verkürzen die UDRE-Kosten.

## Ergebnisse auf #2943 und #2947

Die lokalen Läufe auf beiden Archivständen stimmen überein. Alle vier Jobs auf #2947 bestätigen die Ergebnisse mit NetworkX 3.4.2. Die Tabelle enthält **bedingte Obergrenzen in CPU-Takten** für den jeweiligen Vektorkörper bei einem logischen Slot. Die Kosten der Hardwareauswahl und des Vektorsprungs, verschachtelter Interrupts und weiterer Unterbrechungen nach deren Rückkehr kommen in einer Zeitfensterrechnung hinzu.

| Board | Expandierte Zustände | Timer1 gesamt | Davon maximal gesperrt, kumuliert | Größte interne Lücke |
|---|---:|---:|---:|---:|
| RF1000 | 72.327 | 12.897 | 5.259 | 1.384 |
| RF2000 | 73.874 | 13.219 | 5.569 | 1.379 |
| RF2000v2 | 73.874 | 13.219 | 5.569 | 1.379 |
| RF2000-X44 | 72.180 | 12.849 | 5.211 | 1.379 |

Auf allen vier Boards kostet der UDRE-Körper bei leerem Ring bis zu 54 und bei Byteübernahme bis zu 80 Takte. Für die kumulierte Sperre werden die geschlossenen Zustände und die verzögerte Zulassung nach SEI bzw. SREG-Wiederherstellung berechnet. Die interne Lücke zählt den auf eine mögliche Auswahl folgenden Befehl mit. Der mögliche Eintritt eines Interrupts sagt noch nichts darüber aus, welcher Vektor gewinnt. Die größte Lücke überschreitet bereits allein das konservative RX-Budget von 1.280 Takten. Die Rechnung ist damit zu weit für einen positiven globalen Nachweis. Die jeweilige Erreichbarkeit mit zulässigen Daten und einer konkreten Vorgeschichte muss zusätzlich geprüft werden.

Ein Nachfolger benötigt dieselbe Rechnung auf seinen tatsächlichen Bildern. Weder der historische P0-Vergleich noch das H2-Durchsatzziel werden durch diese Zusatzprüfung positiv gesetzt.
