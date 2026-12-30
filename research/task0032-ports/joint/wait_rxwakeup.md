# X44 · Wann kann E0 die erste Bewegung freigeben?

**Vor C + 901.786 kann N15 noch keinen aktiven X-Auftrag hinterlassen.**
Beim ersten regulären Vergleich bei +471.154 muss erst der E0-Treiber
aufwachen. Entscheidend für die Freigabe ist der Zeitpunkt der
Millisekundenprobe innerhalb von Timer1. Das auslösende Flag darf
früher eintreffen.

## Welche Bewegung bereits veröffentlicht ist

Arduino #2995, C bei 120.474.342. Der [Prüfer](wait_rxwakeup.py)
erweitert den [Speichervergleich](wait_rxstate.md) bis zur ersten
Rückkehr des Planers an den äußeren Schleifenkopf bei +77.695, also
noch vor dem [Schnitt bei +80.400](wait_rxcredit.md). Der Lauf ohne
zusätzliche Pause belegt folgenden Eingang. Für andere Vorgeschichten
gelten dieselben Felder als Bedingungen.

* Der Ring enthält die drei restlichen Warteeinträge und auf Platz
  20 das erste echte Segment. Die Deltas lauten 1.402, 0, 0 und 4,
  der Richtungswert ist 0x9e. Die X- und E-Bewegungsbits sind gesetzt.
  Ein thermisch verworfener E-Anteil benötigt eine eigene Rechnung.
* Beide Masken in MotorWake stehen auf 0x07, das Werkzeug hat ID null.
  Z-Ziel und Ist stimmen bei null überein, E-Saldo und Vorhalt sind
  null, COMPA ist aus. Von 7.355 Überläufen stammen 7.531 ms und
  ein Bruchteil von 65.
* Nach den [vier Entnahmen](wait_rxwaiting.md) ist dieser Eintrag
  vorne. Der Lookahead verändert die Endrate und das zugehörige
  Join-Bit. Die Grid-Fortschreibung ändert Planungsdaten. Eine
  Wiederholung setzt identische Deltas voraus. Alle späteren
  X-Segmente haben 30 oder 31 Schritte. Im geprüften Quellstand
  gibt es keinen Aufruf von `block()`. Die Warte- und Aufgabenbits,
  der Richtungswert und die Deltas bleiben erhalten.

Die normalen Bedingungen zu exklusiven Schreibern, gültigen Objekten,
unveränderten Versätzen, gesunder Queue und vollständig bedienten
Timer0-Überläufen gelten weiter. Keine Abschaltung, Stornierung,
andere Motoranforderung, direkte Bewegung oder Bedienaktion. Ohne
nominalen Schritt und bei durchgehend leerem aktivem Zeiger im
Vordergrund bleibt die [Z-Korrektur am Ort](wait_rxv2.md) ausgeglichen.

## Der 27. Millisekundenschritt

Der Überlauf O7379 bei +459.418 ist vor dem ersten Vergleich beendet.
Ab dann beträgt die Uhr mindestens 7.556 ms mit Bruchteil 12. Das
erstmalige Setzen von E0 schreibt den Zeitstempel nach dem Setzen
des Ausgangs. Eine spätere erste Anforderung kann die früheste
Freigabe nur verschieben. Jeder Überlauf erhöht den Bruchteil um
drei. Bis O7406 bleibt er unter 125.

| Ereignis | Takt ab C | Höchstmögliche bisherige Differenz in ms |
|---|---:|---:|
| Erster regulärer Vergleich | 471.154 | 0 |
| O7405 | 885.402 | 26 |
| O7406 | 901.786 | 27 |

Selbst beim frühesten Zeitstempel kann erst die tatsächliche
Uhrfortschreibung im Dienst von O7406 genügen. 56 Aufrufe im
verknüpften Programm prüfen die erste Anforderung und die erneute
Abfrage für jedes Alter von 0 bis 27. Erst beim letzten Wert gibt
`enableSteppers` die Bewegung frei. Die [Timer1-Kosten](wait_rxwakepath.md)
gelten bis zur letzten erfolglosen Abfrage. Eine konkrete Zahl
von Wiederholungen oder ein elektrischer Zustand am Gerät folgen
daraus nicht.

## Wiederholung

Mit aktiven Assertions und den [Eingaben der Referenzfahrt](wait_rxphase.md)
ab `research/task0032-ports`. `CUT` enthält nur die markierte Zeile samt LF.

```sh
python3 -B -m unittest joint.wait_rxwakeup_test
python3 -B joint/wait_rxwakeup.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXWAKECUT ' > "$CUT"
python3 -B joint/wait_rxwakeup.py check "$ZIP2995" "$FIRMWARE" "$CUT" | sha256sum
```

SHA-256 der Ergebniszeilen einschließlich LF

* Vorlauf `14f8c55997268ab59293286ecc705dfe2d017b4027567e01a44a9966a54e2054`
* Rechnung `fe24ec9d23ffabf4fb8395c11c38e6f99b82e53c00dde99632d71321d2890490`
