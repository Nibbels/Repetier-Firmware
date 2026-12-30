# X44 · Wann die blockierende Ausgabe keinen Transportfehler setzt

**Unter den folgenden Bedingungen bleibt `blockingTxFailed_` ab dem
Nullsetzen bei `0x2a104` gelöscht.** Auf Arduino #2995 entfällt damit der
erste Test bei `0xf152` als Grund für den Stopp bei `0x711a`. Die unteren
sieben Verlustbits und der fatale Replay-Zustand bleiben getrennte
[Stoppgründe](wait_activedirect.md).

## Was für jeden wartenden Aufruf gelten muss

* Intakte Objekte, Register und Stack, r1 null, keine fremden oder
  fehlgeleiteten Schreibzugriffe. Nur der Vordergrund veröffentlicht
  im [64er-Ring](wait_tx.md), nur TX entnimmt. Bei Rückstand ist
  UDRIE0 nach abgeschlossener Veröffentlichung gesetzt. UART0 läuft
  mit 250.000 Baud und 8N1, UDR wird binnen 640 Takten frei.
* Vordergrund mit gesetztem I während der Wartezeit, CPU wach, keine
  Neuinitialisierung. Nur die Vektoren 17, 21, 22, 23, 25 und 26.
  Nur Timer1 kann andere Dienste einlassen. Die Wiederaufnahme nach
  RETI führt einen Befehl aus, bevor die nächste Auswahl möglich ist.
* Ab den verwendeten Vordergrundgrenzen ohne laufenden Dienst gilt
  für jedes Präfix der Dauer t das [gemischte Budget](wait_column.md).
  Für Timer1, A, B, Überlauf und RX sind höchstens
  `2 + ⌊t/3001⌋`, `2 + ⌊t/2470⌋`, `2 + ⌊t/4096⌋`,
  `2 + ⌊t/16384⌋` und `4 + ⌊t/640⌋` Auswahlen zulässig.
  Jede zählt mit voller Eigenzeit einschließlich Eintritt und RETI,
  auch bei Verschachtelung. Timer1 kostet bis 1.570, einmal zusätzlich
  146, RX bis 82. Für A, B und Überlauf prüft die Rechnung sowohl
  231/740/85 als auch 262/850/87 Takte. Ob die Bedingungen ab Start
  bei jeder Wartezeit gelten, bleibt offen.

## Warum der Zähler nicht ausläuft

Der [Prüfer](wait_activeblock.py) findet genau zwei direkte Setzstellen
für `0x0523`. Vor `0x2a08c` muss die letzte Probe einen vollen Ring
zeigen. Vor `0x2b0ac` kann die Probe schon freien Platz zeigen. Die
beiden Aufrufer bei `0x276c4` und `0x2770c` reichen nach erfolgreichem
`finish()` höchstens 63 Bytes einschließlich CR/LF weiter. Beide
Wege werden für alle 256 Eingangsgrößen ausgeführt. Solange weniger
Platz frei ist, muss noch mindestens ein Byte im Ring stehen.

Bei festem Kopf wächst die freie Kapazität mit jeder Entnahme um eins,
auch über den Indexüberlauf. Jede beobachtete Änderung lädt das
Zeilenbudget bei `0x2b0c8` erneut mit 4.096. Ein Ablauf mit I = 1
verlangt also 4.095 volle Rücksprünge ohne Fortschritt seit dem letzten
Laden. Nach 64 solchen Runden sind mehr als 640 eigene Takte vergangen.
UDR ist dann frei. Betrachte die nächsten 100 Runden, weit vor der
letzten Probe. Auch ein TX kurz nach einer alten Probe würde spätestens
bei der nächsten Probe auffallen.

| Wartebeginn | Takte je Runde | Offene Stellen in 100 Runden | Fremde Dienste bei B = 740 | Bei 262/850/87 |
|---|---:|---:|---:|---:|
| `0x2a076` | 11 | 700 | ≤ 179 | ≤ 413 |
| `0x2b09a` | 32 | 1.800 | ≤ 264 | ≤ 595 |

Die [Auswahlzählung](wait_ack.md) beginnt nach dem ersten ausgeführten
Befehl und endet vor dem nächsten Schleifenanfang einschließlich der
Auswahl dort. Übersprungene Befehle zählen nie. Die Zeile enthält
CALL, sechs Befehle von `transmitFree()` einschließlich RET und den
Rücksprung. Ohne TX müsste jede offene Stelle eine eigene fremde
Auswahl haben. Selbst wenn alle verschachtelten Dienste dafür zählten,
reichen die Anzahlen aus dem ersten Fixpunkt für die 100 Runden nicht.

Negativkontrollen im Bild erreichen beide Fehler bei gesperrtem I sofort
und bei festgehaltenem Tail nach 4.096 Runden. Bei 61 freien Plätzen
und 63 angeforderten Bytes genügt je eine Entnahme vor den Folgeproben
der Runden 4.095 und 8.190. Ohne die zweite Entnahme setzt Runde 8.191
den Fehler. In Runde 4.096 erfolgt bei unverändertem Anfangsbudget
schon vor der nächsten Zeilenprobe der Abbruch.

## Zeit bis zu einer Entnahme

Für eine durchgehend offene Folge mit höchstens fünf Takten je Befehl
und anhaltendem Rückstand gilt ab einer Vordergrundgrenze auch bei
anfangs belegtem UDR eine Frist bis zum Schreiben von `tx_.tail`.
Ohne TX bis unmittelbar vor t wären höchstens
`640 + 5 × (1 + N(t)) + D(t)` Takte erklärbar. N und D zählen alle
fremden Dienste und deren Takte. Ein Befehl darf die erste Freigabe
überdecken oder beim Gleichstand beginnen. Jeder spätere Befehlsstart
braucht einen eigenen Dienst. Bei t = 77.333 liegt die Summe bei
77.332 mit N = 210. TX muss also spätestens bei 77.332 beginnen.
Die drei schreibenden Pfade kosten 74, 78 oder 84 Takte. Bei allen
endet der UDR-Zugriff bei +42 und die Tail-Buchung bei +46. Damit
gilt **77.378**, mit den höheren Preisen **257.770**. Die Frist gilt
nur bis zur ersten Entnahme und setzt die offenen Stellen bis zur
Auswahl voraus.

Ist UDR bereits sichtbar frei, genügen bei den Preisen 231/740/85
**98 aufeinanderfolgende offene Stellen** ab der ersten zulässigen
Auswahl. Der Timer1-Graph liefert bis RETI höchstens 293 Takte ohne
Öffnung. Alle übrigen Wege öffnen mindestens bei `0xe7a4`, `0xe7a6` und `0xe7a8`.
Für jede mögliche Anzahl k vollständig ausgeführter Timer1 mit
Öffnungen berechnet der Prüfer den Fixpunkt für 490 eigene Takte erneut.
Von n erlaubten Timer1 dürfen dabei höchstens k den langen Preis haben.
Mindestens 3k Dienste sind bereits im Timer1 verbraucht. Über alle k
bleiben höchstens 97 für den Vordergrund. Für die Zeit bis zur Entnahme
gilt der volle Fixpunkt ohne Abzug, 56.649 + 46 = **56.695** Takte.
Enthält jeder Timer1 mit Öffnungen das [vollständige X-Fenster](wait_xdrain.md),
dürfen 14k abgezogen werden. Dann bleiben bei 25 Stellen nur 24
verdeckbar, die Frist beträgt **56.248**. Für eine beliebige Fortsetzung
mit Masken oder neuen Ausgaben gilt daraus keine Gesamtfrist.

## Nachprüfung

Ab `research/task0032-ports` mit den Eingaben von
[wait_activedirect](wait_activedirect.md) und aktiven Assertions.
Kein Nachweis einer konkreten Vorgeschichte oder Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_activeblock_test
python3 -B joint/wait_activeblock.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`491596fbf933cfe3479b238e8331781d5fe3f695d697ed4abdaa275051b5488f`.
