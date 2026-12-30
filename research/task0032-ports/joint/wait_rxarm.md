# X44 · Timer1 beim ersten möglichen Warmup

**Auch bei teilweise veröffentlichter Queue entfallen Position 30
für das erste wartende Byte und Position 33 für das zweite.** Im
engeren Modell bleiben für die Zweierfolge nur 57, 58 und 59. Die
erste Position zählt ab dem M von M104. Keine zusätzliche Annahme
zum Zeitpunkt der ersten Warmup-Veröffentlichung ist dafür nötig.

## Der früheste Folgetermin

Für die [ersten sechs Leerlaufentscheidungen](wait_rxtimeline.md)
gelten deren Voraussetzungen einschließlich des Referenzpräfixes,
der Z-Uhr nach dem dritten Impuls und der Timer0-Phase auf Arduino
#2995. Sie liefern das Timer1-Flag bei +17.994 mit TOP 3.000 und
`stepperWait` null. Zeit null ist das erste Byteende 114.638.895.
Das G1-LF bei +17.280 kann bis dahin verarbeitet worden sein.

Der [Prüfer](wait_rxarm.py) betrachtet daher alle drei verbleibenden
[Queue-Wege](wait_rxascii.md). Timer1 ist während der Ausführung
selbst gesperrt. Bis zum ersten möglichen neuen Vergleich sind
weder ein überlaufender 16-Bit-Zähler noch eine mehrdeutige
Übernahme erforderlich. Wie zuvor gelten die regulären ungestörten
CTC- und Registerbedingungen.

| Entscheidung bei +17.994 oder später | Ursprünglicher TOP vor der letzten Anhebung |
|---|---:|
| Leerlauf | 3.000 |
| Warteeintrag bleibt | 2.000 |
| Warteeintrag scheidet aus | 32.768 vor einer möglichen Verkürzung durch die Z-Korrektur |

Zum Flag sind seit dem dritten [Z-Korrekturschritt](wait_rxepoch.md)
höchstens 25.174 Takte angerechnet. Von mindestens 42.014 bleiben
16.840. Bis einschließlich der Phase 2.000 kann daher keine
Korrekturflanke entstehen. Ein positiver Wiederholungstermin liegt
bei mindestens 16.840. Ein gesperrter Korrekturpfad liefert null und
lässt den ursprünglichen TOP stehen. Die abschließende Zählerprobe
kann den gewählten TOP nur anheben. Beim kurzen Weg sind 160 Takte
Zuschlag wirksam, sonst 128.

Damit reicht eine Rechnung bis Phase 2.000. Solange Timer1 noch
nicht ausgewählt ist, gilt der alte TOP 3.000. Während des Aufrufs
gilt zunächst 61.000. Kein vorher zu diesem Zeitpunkt möglicher
Schreibzugriff liefert einen TOP unter 2.000. Der nächste Vergleich
kann somit **frühestens bei +19.995** ein Flag setzen. Eine lange
Wartezeit vor der Auswahl oder bis zur Rückkehr ist erlaubt.
Für diesen Dienst wird keine weitere Leerlaufperiode vorausgesetzt.

## Die beiden Empfangsfenster

Ohne laufenden Timer1 am ersten Byteende gilt die separate
[Rückstaurechnung](wait_rxbusy.md). Andernfalls kann nur der Dienst
des Flags +17.994 laufen. Seine Vorgänger sind bis dahin beendet.

* Position 30 endet bei +18.560. Die letzte zulässige RX-Auswahl
  liegt bei +19.806. Es fehlen noch 189 Takte bis zur frühesten
  neuen Timer1-Fälligkeit. Die [Rechnung ohne neuen Timer1](wait_rxcarry.md)
  liefert im betrachteten Zweig höchstens 1.157 Takte bis UDR0.
* Bei Position 33 als zweitem wartendem Byte beginnt der Rückstand
  mit Position 32 bei +19.840. Erst 155 Takte später könnte ein
  weiterer Timer1 fällig werden. Der bei Rückstaubeginn laufende
  Aufruf konnte somit keine Restzeit fortsetzen. Die Rechnung mit
  einem beliebig frühen **weiteren** Timer1 ergibt höchstens 1.116
  Takte ab dem zweiten Byteende.

## Verbleibende Positionen

| Bedingung für die Queue | Erstes wartendes Byte | Zweites wartendes Byte |
|---|---|---|
| Nach dem ersten G1-LF beliebige reguläre Veröffentlichung | 12, 31, 32, 37, 38, 43, 44, 45, 50, 51, 56, 57, 58, 63, 64 | 57, 58, 59 |
| Zusätzlich bei den Entscheidungen 6 bis 10 weiterhin leer | 12, 31, 44, 45, 50, 56, 57, 58, 63, 64 | 57, 58, 59 |

Diese offenen Positionen sind keine beobachteten Fehler. Für sie gilt
der [Vergleich der simulierten Abläufe](wait_rxreview.md) weiterhin
nur innerhalb der jeweils geprüften Zeitlagen.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie für den Leerlauf. Der Lauf bindet dessen Ergebnis,
wiederholt die 440 Queue-Prüfungen und prüft 42 verknüpfte Ausschnitte
mit festen Zählerständen, einschließlich der Anhebung ab 1.841.
Die [Tests](wait_rxarm_test.py) behandeln auch die Grenzgleichheit
und abweichende Eingangszustände.

```sh
python3 -B -m unittest joint.wait_rxarm_test
python3 -B joint/wait_rxarm.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich Kennung und LF
`1e5d09ee7d8cd8d85a15a2d1e379a8beb1c9f2f68e0feba306dc6f1b042f62fd`.
Keine Hardwarefreigabe.
