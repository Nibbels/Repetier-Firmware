# X44 · N269 mit Temperaturdienst bei 275 ms

**Die erste Lesung ist binnen 1.201 Takten möglich, auch wenn der
Vordergrund die Meldung B34017 schon im Fenster verbraucht.** Für
die folgenden beiden Ränge gelten 1.683 und 1.767 Takte ab demselben
Byteende. Der [Prüfer](wait_rxfork269.py) verwendet für alle 22 Bytes
die [breite Kurve bei Bettanforderung null](wait_rxcruisefg.md).
Die beiden Tick-Bits am Eingang +29.205.153 und die übrigen
[Eingangsbedingungen](wait_rxforkfgspan.md) bleiben vorausgesetzt.
Die Rechnung liest weder die Kurvenauswahl noch den späteren
Tick-Befund bei +29.226.964. Alle Zeiten gelten ab C = 120.474.342
auf Arduino #2995.

## Warum ein Timer1 beim ersten Rang reicht

Wartet RX bei der Rückkehr eines alten Timer1 bereits auf seine
erste Auswahl, könnte ein frischer Timer1 nur ab 4.568 − 4 = 4.564
Takten nach dem alten Anker stören. Ab dem Anker reicht aber bis
zur Auswahl im ersten Rang weniger Arbeit. Der
[Timer1-Pfad](wait_rxforkmoremove.md) kostet noch höchstens 756
eigene Takte. Für bis zu drei Verdrängungen nach RETI kommen 374
Takte Vordergrund hinzu. Die Rechnung beginnt im alten Timer1 und
erfasst den Vordergrund ab dessen RETI samt Pflichtbefehl. Es gibt
dort keinen beliebigen Anschnitt. Der einzelne E-Puls und seine
Abschaltung kosten zusammen höchstens 376 Takte.

Im Zeitfenster von 4.564 Takten reichen nach der
[UART-Zählung](wait_rxrastertail.md) elf Dienste je Richtung.
Während Timer1 kann der Vordergrund TX nicht nachfüllen. Nach der
Rückkehr hat das wartende RX Vorrang. Mit der uneingeschränkten
Antwortzeit für B und O von 1.410 und 1.496 Takten passen höchstens
zwei B und ein O einschließlich Übertrag in die Rechnung.
Damit genügen 756 + 374 + 376 + 11 × 166 + 2 × 339 + 80 = 4.090
Takte. **474 Takte trennen die Grenzen.** Für die beiden Folgeränge
bleiben die Kosten mit altem und frischem Timer1 erhalten.

## B34020, O9134 und die Abschaltung

Nur an Position 7 und 8 ab null sind alle drei Verdrängungen für
Rang null zu prüfen. Die Auswahl von X8301 liegt spätestens bei
+29.209.765, vor beiden Byteenden. X8302 kann frühestens bei
+29.214.141 stören, also 1.424 bzw. 784 Takte nach dem Byteende.
Ohne eine vorherige Verdrängung wäre RX spätestens nach
84 + 368 = 452 Takten an der Reihe. Beginnt das Warten in einem
UART-Dienst, folgt dem Rest von höchstens 84 Takten der Vordergrund
ab RETI. Bei beliebigem Anschnitt im Vordergrund selbst fallen
statt dieses Rests [sechs Takte](wait_rxsettle.md) an. Ein
angeschnittener A-, B- oder O-Dienst zählt bereits zur ersten
Verdrängung. Ein frischer Timer1 kann deshalb höchstens zwei
dieser drei Dienste enthalten.

Für den alten Timer1 samt Rückkehr oder den Vordergrund mit einem
späteren frischen Timer1 reichen damit 589 eigene Takte. Die erste
Lesung kostet höchstens 84 + 589 + 145 + 270 + 80 + 33 = 1.201.
Bei Position 9 liegt O9134 schon 19 Takte vor dem vorigen Byteende.
Nur beim Neubeginn nach einer strikt früheren Lesung entfällt dieses
Flag nach der [Vorgängerregel](wait_rxforkearly.md). Bei Gleichstand
der Lesung mit dem Byteende läuft der vorige Rang weiter.

## Reichweite und Wiederholung

Die alte enge Auswertung bleibt reproduzierbar. Diese Zusatzrechnung
ersetzt allein für N269 die Voraussetzung, dass B34017 am späteren
Schnitt noch aussteht. Die Übernahme des Eingangszustands, die
Lücken zu den Nachbarfenstern, B33626 und das reale Hostverhalten
bleiben getrennte Fragen. Die unabhängige Aufzeichnung liefert als
größtes Einzelalter 391 Takte. Keine Freigabe am Gerät.

Der Prüfer erwartet das Verzeichnis der vier Aufzeichnungen und
die Ergebniszeilen FORKFGSPAN und FORKMOREMOVE einschließlich LF
in dieser Reihenfolge, mit aktiven Assertions. Die
[Tests](wait_rxfork269_test.py) prüfen auch Gleichheit am Anker,
Gleichzeitigkeit der Auswahl, einen abweichenden Folgetermin und
die beiden Paketgrenzen.

SHA-256 von `WAIT_RXFORK269` einschließlich LF
`d27b1be6ee54b7e173683116629bd4d1bc1d49301480c0e8d70ea7c946d5176b`.
