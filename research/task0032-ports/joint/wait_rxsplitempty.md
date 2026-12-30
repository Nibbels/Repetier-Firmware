# X44 · Zwei leere Empfangspuffer innerhalb von N102 und N106

**In den vier Referenzfahrten auf Arduino #2995 sind bei der
Rückkehr nach X3019 sechs und nach X3157 zwölf Bytes des laufenden
Pakets bereits gelesen.** Der [Prüfer](wait_rxsplitempty.py)
verlangt eine leere Hardware-FIFO und einen abgeschlossenen
RX-Dienst. Die Software darf bereits empfangene Bytes weiterhin
im Ring halten. Die beiden Zustände sind zusätzliche beobachtete
Eingangsbedingungen für die weitere Zeitrechnung.

Alle Angaben in der Tabelle sind Takte ab dem ersten Byteende
des jeweiligen Pakets. Dieses liegt bei C + 9.531.212 und
C + 9.920.572 mit C = 120.474.342.

| Ereignis | N102 | N106 |
|---|---:|---:|
| Letztes Byteende vor dem Schnitt | 3.200 | 7.040 |
| RX-RETI | 3.286 | 7.123 |
| Timer1-RETI | 3.512 | 7.403 |
| Erstes Byteende danach | 3.840 | 7.680 |
| Nächster Timer1 | 4.764 | 8.776 |
| E-Abschaltung | 4.878 fällig | 6.154 beendet |
| Überlauf | 4.942 | 8.798 |
| COMPB | 5.006 | 8.862 |

Das [Bewegungsmodell](wait_rxmorex.md) hat bis dahin jeweils
den einzigen E-Grundschritt und alle Linienwechsel im Fenster
erfasst. Die verbleibenden Schritte sind gewöhnliche X-Schritte
ohne neue Buchung. Im ersten Fall steht die E-Abschaltung noch
aus. Im zweiten ist COMPA bereits gesperrt. Die Prüfung umfasst
den aktiven Queue-Eintrag, seine Nachfolger, den Timerstand,
den Vorhalt und die [Vordergrundbedingungen](wait_rxhighfg.md).
Der Speicher einschließlich der 32 Register ist an jedem
Schnitt mit einem eigenen SHA-256 gebunden.

Die Rechnung darf die Wartefolgen nur an diesen bestätigten
Punkten teilen. Ein anderer Start, ein noch laufender RX-Dienst
oder ein früheres nächstes Byteende erfordern eine neue Prüfung.
Ein Vergleich aller vier Läufe mit gemeinsamem Anfang belegt
keine freie Phasenwahl. Keine Hardwarefreigabe.

## Wiederholung

Auf das Verzeichnis der vier Pausenläufe und die Ergebniszeilen
`HIGHFG`, `HIGHGRID` und `MOREX` samt LF folgen die sechs
[Simulationseingaben](wait_rxphase.md). Der [Aufnahmelauf](wait_rxmorecut.md)
kann für beide Auswertungen gemeinsam ausgeführt werden.
`finish` erwartet als letztes Argument die unveränderte letzte
Tabelle aus `wait_rxmorecut.observe`. Die [Tests](wait_rxsplitempty_test.py)
verwerfen unter anderem ein RX-RETI genau auf dem Schnitt.

Für beide Ergebnisse in einem Durchgang mit denselben Argumenten
wie bei MORECUT und eingeschalteten Assertions. Die beiden
letzten Zeilen enthalten zuerst MORECUT und dann SPLITEMPTY.

```sh
python3 -B -m joint.wait_rxsplitempty --both "$POSTFG" "$HIGHFG" \
  "$HIGHGRID" "$MOREX" "$RUN" "$FW2992" "$ZIP2992" "$BOOT" \
  "$OBJDUMP" "$APP2995" "$ZIP2995"
```

SHA-256 von `WAIT_RXSPLITEMPTY` mit LF
`7de98ea47e5c0377bd0b121155b3de5bc90bb04a41959255729e150aafa299d0`.
