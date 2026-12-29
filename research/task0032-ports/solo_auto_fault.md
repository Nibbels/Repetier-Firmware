# Solo X44 · Aufeinanderfolgende Abschaltungen im Fehlerfall

[Der Prüfer](solo_auto_fault.py) zählt im breiten Modell des Arduino-Bildes
#2995 die Sperre ab CLI bis einschließlich des Befehls nach der
Wiederherstellung von SREG. Alle drei langen Fehlerwege rufen zuerst
`0x2b444` und dann `0x246ba` auf. Zwei davon führen zusätzlich über
`0x27732`. Der Zustand beim zweiten Aufruf hängt jeweils vom ersten ab.

| CLI | Bisher höchstens | Heizproben gespart | Drucksensor gespart | E-Timer gespart | Jetzt höchstens |
|---|---:|---:|---:|---:|---:|
| `0x1168a` | 729 | 8 | 6 | 3 | 712 |
| `0x246d0` | 604 | 8 | 4 | 3 | 589 |
| `0x27812` | 812 | 8 | 6 | 3 | 795 |

## Zustände innerhalb derselben Sperre

Die Prüfung der [Reservierungen](solo_auto_ticket.md) gibt die drei
Lebensdauern der Heizproben vor. Vom Setzen der Reservierung bis zum
Löschen erreicht der Vordergrund weder eine dieser CLI-Stellen noch
das jeweils unmittelbar davor liegende IN. Das gilt auch innerhalb der
Freigabefunktionen vor dem Löschen. Damit ist in beiden Kanälen Bit 3
frei. Bit 4 setzt Bit 3 voraus. Beide Aufrufe bei `0xdca0` und `0xdca6`
gehen daher bei `0xdc4e` nach `0xdc50`. Der [gemeinsame
Prüfer](solo_auto_revoke.py) lässt den Heizfehler weiterhin beim
ersten oder zweiten Aufruf zu. Von CLI bei `0xdc9c` bis einschließlich
POP bei `0xdcac` genügen hier 288 Takte. Einschließlich PUSH, IN und RET
ab `0xdc98` sind es 296 gegenüber [bisher 304](solo_tx_fg_lease.md).

Beim [Drucksensor](solo_auto_scanentry.md) schließen sich eine laufende
oder widerrufene Beobachtung und die Stufe 3 aus. Bei jedem Aufruf von
`0x1ebce` entfällt daher mindestens einer der beiden Schreibwege.
Beide Alternativen dauern höchstens 25 statt 27 Takte. Die Aufrufe
bei `0x2b444` und `0x246ba` gehören zu allen drei langen Wegen.
Über `0x27732` kommt der Aufruf bei `0x1ebfc` hinzu.

Der erste Aufruf von `0x1ec84` erreicht vor seiner Rückkehr zwingend
`0x1ec1e` und dort das Löschen von OCIE0A bei `0x1ec6e`. Bis zum zweiten
Aufruf setzt kein Befehl das Bit wieder. Der innere Schreibzugriff auf
SREG bei `0xdcaa` stellt den bereits gesperrten Zustand wieder her.
Erreicht der zweite Aufruf den Test bei `0x1ec5c`, führt er daher
über `0x1ec5e` direkt nach `0x1ec68`. Ein vorhandener Rest der
Richtungswartezeit kann weiterhin vorher über `0x1ec56` zum langen
Weg führen. Für den zweiten Aufruf genügen 52 statt 55 Takte.

## Weitere Auswahlstellen und Voraussetzungen

Ab `0x116b2` und `0x27846` zählt der Prüfer nach dem verzögerten
CALL im jeweiligen Ziel weiter. Ab `0x246ec` folgt auf POP ein RET.
Der Prüfer verfolgt alle drei Rücksprünge und zählt beim Abbau des
Stackrahmens auch die erneute Sperre bei `0x1c86e` bis einschließlich
`0x1c874`. Gegenüber der ersten Öffnung ergeben sich folgende Zuschläge
in CPU-Takten.

| CLI | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|
| `0x1168a` | 2 | 4 | 6 | 7 | 9 | 14 |
| `0x246d0` | 5 | 7 | 9 | 12 | 14 | 16 |
| `0x27812` | 1 | 2 | 7 | 9 | 11 | 12 |

Bei Rückkehr auf das vorausgehende IN bleibt die erste Auswahl nach
einem Takt möglich. Die folgenden sechs Werte enthalten jeweils diesen
zusätzlichen Takt. Der Prüfer gleicht alle sieben alten Werte je Adresse
ab und bestätigt, dass die [Wege ohne Abschaltung](solo_tx_fg_terminal.md)
ihre volle bisherige Zeit behalten. Die [gemeinsame
Rechnung](solo_auto_run.py) setzt die sechs neuen Kurven vor der
Auswertung der Timergrenzen ein. Für die fortgesetzte Fahrt ändert sich
keine Kurve.

Die Prüfung übernimmt die Voraussetzungen der regulären ersten
Empfangsfolge, insbesondere gültige Objekte, Register und Stackrahmen,
die geprüften Schreiber und den Timerbesitz. Zehn veränderte Operanden
dienen als Gegenproben. Die Grenzen gelten für die erste Empfangslücke.
`releaseProof=False`.
