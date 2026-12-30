# X44 · Gemeinsame Prüfung der Empfangszeiten ab G28

**In den vier vollständigen Druckfahrten stimmen Arduino #2995 und
#3000 in allen 22.936 Empfangsintervallen je Programm überein.** Die
größte beobachtete Zeit vom Byteende zur UDR0-Lesung beträgt 948 Takte.
Bei 640 verschobenen Starts des zweiten ASCII-Blocks auf #2995 beträgt
sie 961. In diesen Läufen gab es keinen früheren Empfangsverlust als
Auslöser des Transportstopps. Andere Abläufe bleiben offen.

## Was gemeinsam geprüft ist

Der [Prüfer](wait_rxreview.py) bindet elf Ergebnisse einschließlich
der [Vorgeschichte mit 33 Berichten](wait_activehistory.md). Er prüft
die vollständigen Ergebniszeilen mit LF und vergleicht Quellprogramm,
Startzustände und gemeinsame Zahlen der beteiligten Rechnungen.

* [G28 und LF](wait_rxstart.md) liegen bei der geprüften Startphase
  auch mit den höheren Dienstkosten unter 1.280 Takten. Die vier
  Grenzen betragen 1.210, 1.047, 1.047 und 577 Takte.
* Bis zum [Ende des zweiten ASCII-Blocks](wait_rxascii.md) plus 1.279
  Takte gibt es noch keine nominale G1-Bewegung. Bei erfolgreicher
  Referenzfahrt und den Bedingungen des [Timer1-Nachweises](wait_rxwarm.md)
  dürfen weiterhin bis zu 13 Z-Korrekturschritte ausstehen. Der
  [Vordergrund](wait_rxfront.md) und die [Timer0-Dienste](wait_rxpoll.md)
  setzen keinen bestimmten späteren Ablauf der vier Fahrten voraus.
* Der [Rückstau](wait_rxbusy.md) reicht bis zur ersten denkbaren
  Fristüberschreitung. Bei festen Byteenden im engeren Profil betrifft
  die [verfeinerte Rechnung](wait_rxcarry.md) noch 26 Positionen für
  das erste und fünf für das zweite wartende Byte. Für die Bedingung
  ohne Heizsperre zählt auch eine bereits begonnene Sperre. Ein
  rechnerisch offener Fall ist kein festgestellter Verlust.
* Der [vollständige Vergleich](wait_rxbuild.md) und die
  [Vorgängerrechnung](wait_rxchain.md) benutzen die tatsächlichen
  [Entscheidungsintervalle](wait_rxwindow.md) von G28 bis zum letzten
  V2-Byte. Für #2995 deckt die [Timer5-Rechnung](wait_rxlease.md) die
  vier Fahrten vom Timerstart bis zum Ende einschließlich Nachlauf ab.
  Der kleinste Abstand zur Schutzgrenze beträgt 1.463.422 Takte.
* Die [verschobenen Starts](wait_rxshift.md) untersuchen auf #2995
  nur die 64 ASCII-Bytes nach G28. Die längste der 40.960 Lesungen
  betrifft Zeichen 25 bei +148 Takten. Es bleiben 319 Takte bis
  1.280. Bei Versatz null müssen dieselben 948 Takte wie in den
  vier vollständigen Fahrten herauskommen.

Die Startverschiebungen ändern auch die Reihenfolge der Dienste. Die
Aussage für weitere Bytezeiten innerhalb eines Entscheidungsintervalls
setzt dagegen dieselbe Reihenfolge voraus. Das Ergebnis gilt weder
für beliebige Wechsel dieser Reihenfolge noch für einen echten
Repetier-Server. Die statischen Rechnungen bleiben an #2995 gebunden.
Keine allgemeine Paarreduktion, keine Hardware- oder Releasefreigabe.

## Wiederholung

Ab `research/task0032-ports`, Python 3.12 mit aktiven Assertions,
NetworkX 3.4.2, Quellstand `1b16d032`. SOURCE enthält die Prüfwerkzeuge,
FIRMWARE das Verzeichnis Repetier, RUN die vier gebundenen
`pause-*.json`. HISTORY und SHIFT enthalten je die einzelne letzte
Ergebniszeile der Vorgeschichte und der verschobenen Starts. OUT2995
und OUT3000 stammen aus dem vollständigen Vergleich, EXTRA aus dem
separaten Timer5-Lauf. Die Prüfsummen erlauben die Wiederverwendung
dieser lokalen Eingaben. Bei Änderungen die betroffenen Nachweise und
ihre Abhängigkeiten neu erzeugen.

```sh
python3 -B -m unittest joint.wait_rxreview_test
python3 -B joint/wait_rxreview.py "$SOURCE" "$ZIP2995" "$RUN" "$FIRMWARE" "$HISTORY" "$OUT2995" "$OUT3000" "$EXTRA" "$SHIFT" --jobs 3 | sha256sum
```

Der Aufruf führt fünf verknüpfte Prüfungen mit bis zu fünf parallelen
Prozessen erneut aus. Die [Tests](wait_rxreview_test.py) prüfen auch
vertauschte Kennungen, fehlende Ergebnisse und deaktivierte Assertions.
SHA-256 der sortierten Ergebniszeile mit Kennung und LF
`9e351b35335c7845f9e7dce4384492eba2135d6446eba95dfb02f018e036bdae`.
