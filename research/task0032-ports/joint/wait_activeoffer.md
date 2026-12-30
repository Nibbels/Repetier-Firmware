# X44 · Wann der TX-Interrupt bei 0xe802 wirklich bereit war

**Bei 714 der 722 eingeschalteten TX-Interrupts am langen inneren
X-Schritt war das Senderegister noch belegt.** Bei den übrigen acht
gewann TX. Der kleinste Abstand zum nächsten RX-Byteende über alle
722 Stellen betrug 195 CPU-Takte. Keine dieser Stellen erfüllte daher
die Bedingung eines Byteendes innerhalb von 84 Takten.

Erneute Simulation der vier [Fahrten mit Pause vor N238](wait_activevisits.md)
auf Arduino #2995. Pro Lauf wurden alle drei Dateien mit den bisherigen
Prüfsummen verglichen. Sie enthalten unter anderem die Zeiten der
5.734 Empfangsbytes, die Schreibvorgänge für 2.413 Sendebytes und
die Unterbrechungsstellen von 6.430 langen inneren X-Schritten.

## Früher Timer1 und fehlender TX

Der [Prüfer](wait_activeoffer.py) rekonstruiert aus den Schreibzeiten
auf UDR0 Anfang und Ende jeder Übertragung. Die Positionen beider
Ringzeiger werden vor der Auswahl mit allen Veröffentlichungen und
Schreibvorgängen abgeglichen. In allen 722 Fällen war der Sprung
bei `0xe8f6` frei und die unmittelbar vorherige TX-Auswahl P im
selben Timer1. Bis T bei `0xe802` vergingen d Takte ab P. Das vor P
ins Schieberegister gelangte Byte war bei P schon a Takte alt.
Damit wird UDRE0 genau 640 − d − a Takte relativ zu T sichtbar.
Ein negativer Wert bedeutet eine bereits erfolgte Übernahme.

**Die Momentaufnahme von UCSR0A allein würde alle acht TX übersehen.**
Das [Modell](../joint_start.py) erneuert das Flag bei der Auswahl nach
der Aufnahme. Die beiden ausgewählten Fälle je Fahrt entsprechen
genau den [zwei zulässigen Takten](wait_activephase.md) bei freiem Sprung.
Bei N19 kostet der leere Zweig 61 Takte, bei N158 der schreibende 74.

| Linie und X-Flanke | d | a | UDRE0 relativ zu T | Nächster Timer1 fällig / gewählt | Nächstes RX-Ende ab T |
|---|---:|---:|---:|---:|---:|
| N15 · 94 | 313 | 0 | +327 | 1.063 / 1.064 | 2.887 |
| N15 · 1.315 | 82 | 0 | +558 | 1.030 / 1.030 | 3.118 |
| N27 · 11 | 154 | 0 | +486 | 1.004 / 1.004 | 2.406 |
| N47 · 26 | 114 | 0 | +526 | 1.004 / 1.005 | 34.873 |
| N19 · 15 | 453 | 187 | 0 | 3.227 / 3.286 | 1.920 |
| N158 · 25 | 640 | 1 | −1 | 2.129 / 2.130 | 4.479 |

Die ersten vier Zeilen sind alle eingeschalteten Fälle mit nächster
Timer1-Auswahl vor 1.123. Die letzten zwei sind die tatsächlichen
TX-Auswahlen. Die sechs lokalen Abläufe sind je Fahrt identisch und
dürfen nicht als unabhängige Stichproben interpretiert werden.

| Pause | TX an | UDRE0 noch aus | Timer1 vor 1.186 | Vor 1.465 | Vor 1.532 | Kleinster RX-Abstand |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 188 | 186 | 6 | 8 | 10 | 1.920 |
| 200 ms | 189 | 187 | 6 | 11 | 13 | 195 |
| 275 ms | 170 | 168 | 6 | 9 | 11 | 446 |
| 500 ms | 175 | 173 | 6 | 9 | 11 | 1.920 |

Unter 1.532 Takten blieb UDR0 jeweils noch mindestens 92 Takte belegt.
Über alle Stellen liegt der knappste abgewiesene Fall bei einem Takt.
Die tatsächlich beobachtete Timer1-Auswahl liefert keine Frist für
den geänderten Ablauf nach einem zusätzlichen TX.

## Vergleich unabhängig von der Position im Programm

Über alle V2-Pakete N15–273 prüft die [Phasenrechnung](wait_activephase.py)
die 5.666 Byteenden je Fahrt erneut. Das nächste Paket beginnt nach
dem Ende des Vorgängers und gemäß dem fünften zurückliegenden ACK,
mit der zusätzlichen Pause vor N238. Je lückenloser Übernahme c mit
bereits vorher geschriebenem Folgebyte zählt das nächste RX-Byteende.
Die Tabelle filtert diese Übergänge unabhängig davon, ob die CPU
gerade in Timer1 ist. Ein bloßer Phasentreffer kann noch eine ganze
Bytezeit oder länger vom Empfang entfernt liegen.

| Pause | Übernahmen | Phase 0 | Phase 1–85 | Nächstes RX-Ende in 1–85 | Davon mit Timer1 im Fenster |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 1.709 | 1.681 | 6 | 6 | 0 |
| 200 ms | 1.708 | 1.642 | 9 | 6 | 0 |
| 275 ms | 1.708 | 1.643 | 15 | 13 | 4 |
| 500 ms | 1.709 | 1.639 | 6 | 6 | 0 |

Auch bis 319 Takte entsteht hier kein weiteres Zeitfenster. Je Fahrt
bleiben N20, Bytes 7–12 mit Abstand 35. Nur bei 275 ms kommt N240,
Bytes 7–13 mit Abstand 3 hinzu. Timer1 überlappt hier die Fenster
vom Schieberegisterwechsel bis vor den Bytes 8–11. In keinem Fenster
ist `0xe802` zur Auswahl offen.

Die unabhängige Suche über alle wirklichen V2-TX-Dienste findet
6, 6, 10 und 6 Überschneidungen. Nur zwei liegen innerhalb Timer1.
Beide [bekannten Gegenproben](../solo_tx_matched.md) mit N240 treffen
bei `0x2ed9a` und `0x2d290` zu. Die Bytes 10 und 11 enden je zwei
Takte nach Auswahl, gelesen werden sie 106 bzw. 107 Takte nach
Byteende. Sie liegen außerhalb der 14 beobachteten Stellen.
Der ASCII-Vorlauf ist aus dieser letzten Zählung ausgenommen.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports`. Die
[Eingaben](wait_visits.md#wiederholen) sind je Pause die drei
unveränderten Dateien .json, .obs und .visits im selben Verzeichnis.

```sh
python3 -B -m unittest joint.wait_activeoffer_test
python3 -B joint/wait_activeoffer.py "$out" | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`ae479830568aeb0690b82fbe633d46e298de9fc951a82eb1fda7812c1878c693`.
Die Zählung gilt für die vier konkreten Fahrten. Keine allgemeine
Paarreduktion oder Freigabe am Gerät.
