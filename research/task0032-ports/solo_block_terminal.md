# RF2000 Solo · Letzter X-Abstand vor M400

**Am ersten Eintritt in drain() bleiben höchstens drei E-Rückschritte oder ein E-Vorwärtsschritt offen.** Ist der Vorhalt vor der letzten Freigabe positiv, entfällt auch der Vorwärtsschritt. Bis zur letzten steigenden E-Flanke genügen 18.530 + 2 × 6.666 = **31.862 CPU-Takte** bei 16 MHz, also 1,991375 ms. Die [vollständige Fahrt join1](solo_block_stop_intervals.md) erreicht die Grenze von drei Rückschritten. Die Zeitgrenze ist eine konservative Rechnung.

Es gelten die [Bedingungen für den E-Saldo](solo_block_service.md) mit gekoppelten Raten, D = 457.140 oder 480.000 und ohne benötigte 338 Takte Zusatzzeit. Hinzu kommen der verlinkte innere X-Pfad, die Zeitrechnung der letzten G1 mit stationärem Ende und die folgende gemeinsame Lastgrenze. Der [Prüfer](solo_block_terminal.py) liest die Pfade aus #2995. Er benötigt keine vorgegebenen Startzeiten des Hosts.

## Eigener Aufwand und fremde Dienste

N270 hat sieben X-Schritte. Seine einzige Grundbuchung erfolgt vor dem ersten. Von der vorletzten X-Flanke bis zum Abschluss der Vorhaltänderung bleiben die drei Aufrufkontexte des SBI bei 0x2d65e und der Rückkehr bei 0x2d9aa aus dem Aufruf bei 0x2d9a6. Der Schnitt aus den Nachfolgern der Flanke und den Vorgängern der Rückkehr enthält einschließlich beider Grenzen 2.927 Zustände. Vom SBI einschließlich bis vor den Rückkehrbefehl nach updateAdvanceSteps kostet jeder Pfad höchstens 1.284 eigene Takte und enthält höchstens einen Schreibzugriff auf die E-Freigabe.

Vorausgesetzt sind der [laufende Timer0](solo_timer_carry.md), reguläre Druckfahrt ohne Sperre oder Heizfehler, kein Reset und die dortigen IRQ-Bedingungen. Timer1 sperrt sich selbst. Beim SBI läuft kein anderer Dienst. Bis zur Rückkehr läuft kein Vordergrund. Für ein Fenster von t Takten gelten folgende Obergrenzen einschließlich möglicher älterer Aufträge.

| Dienst | Maximal angesetzte Auswahlen | Takte je Aufruf mit Eintritt |
|---|---:|---:|
| Timer0 COMPA | 3 + floor(t / 2.470) | 262 |
| Timer0 COMPB | 2 + floor(t / 4.096) | 1.567 |
| Timer0 Überlauf | 2 + floor(t / 16.384) | 87 |
| UART RX | 4 + floor(t / 640) | 86 |
| UART TX | 4 + floor(t / 640) | 90 |

Bei A ist neben dem autonomen Abstand bei I = 36 ein zusätzlicher Aufruf nach Freigabe eingerechnet. B und Überlauf haben je ein altes Flag und das fortlaufende Raster. Für die serielle Last gelten die beiden angegebenen Ankunftsgrenzen ab SBI. Bei durchgehend 250.000 Baud mit mindestens 640 Takten je Byte decken die vier Anfangsplätze auch zwei ältere RX-Bytes, einen weiteren angeschnittenen Empfang und die nächste Phase ab. TX kann bei freier Hardware zunächst zwei Plätze belegen. Zusätzlich ist der abschaltende Aufruf bei leerem Ring berücksichtigt. Bis zur Rückkehr aus dem betrachteten Abschnitt entfällt der einzige Produzent im Vordergrund. Die Zahl der Aufrufe begrenzt nur die Rechenzeit. Sie sagt nichts über die Einhaltung der einzelnen Lesefristen.

Die Iteration beginnt mit 1.284 und addiert jeweils zur Eigenzeit die Dienste der Tabelle über dem letzten Fenster. Bei **19.551** ist das Ergebnis gleich dem eingesetzten Fenster. Die Kosten der fortgesetzten Timer1-Befehle stehen bereits in der Eigenzeit.

## Ausschluss eines vierten Rückschritts

Zwischen den beiden letzten X-Flanken gibt es keinen Übergang zu einer anderen G1. Vor dem letzten Schritt liegt die Energie bei höchstens 457.140, am Ende bei null. Der Nenner der Sollperiode ist daher höchstens 676, auch im Dreiecksfall. Zwischen beiden X-Flanken liegen mindestens ceil(32.000.000 / 676) = 47.338 Takte. Nach der vorletzten Aktualisierung bleiben davon mindestens 27.787 Takte. Bei durchgehend mindestens zwei offenen Schritten ist ein Puls innerhalb von 19.585 Takten fällig.

In der früheren Rechnung erlaubt nur ein Beginn bei X 6.391 einen vierten Rückschritt am Ende. Dieser Fall hatte für das angebrochene letzte Intervall null Takte angesetzt. Die einzige Änderung bei diesem Index ist die gerade begrenzte Vorhaltaktualisierung. Bereits ein zusätzlicher Puls genügt, um diesen Fall auszuschließen. Bei allen anderen Anfängen bleibt die bisherige Rechnung gültig.

Bei positivem vorletztem Vorhalt würde ein positiver Rest nach der Freigabe vorher mindestens zwei offene Schritte erfordern. Ab dem letzten Wechsel zu mindestens zwei bis unmittelbar vor der Freigabe gilt daher dieselbe Dienstrechnung. Die abschließende Absenkung des Vorhalts auf null zählt zur Summe der Buchungen. Alle 6.392 früheren Anfangsindizes liefern damit höchstens null offene Vorwärtsschritte nach Freigabe.

## Gegenprüfung und Wiederholung

In den 23 F5880-Referenzfahrten vergehen von der vorletzten X-Flanke bis zur erfassten Vorhaltänderung jeweils 330 Takte. Bis zur letzten X-Flanke folgen 47.627 bis 47.988 Takte. Der Vorhalt sinkt zuletzt von zwei auf null. Die Bilanz bei Entleerung liegt bei −3 bis 0 und die letzte E-Flanke zwischen 2.038 Takten davor und 5.341 danach. Maßgeblich für die Rechnung bleiben die größeren Grenzen aus dem verlinkten Programm.

Nach der [Dienstrechnung](solo_block_service.md) mit denselben Argumenten wie [solo_block_positive.py](solo_block_positive.md#gegenprüfung) ausführen. Die letzten vier Verzeichnisse sind nur für den Vergleich der Fahrten nötig.

```sh
python3 -B "$R/solo_block_terminal.py" "$CURRENT" "$ARDUINO" "$BLOCK_ROOT/reference" "$GAP_ROOT/reference" "$SUPPLY_ROOT/reference" "$p"
```

Die Frist beginnt bei der Entleerung. Die Zeit bis dorthin, die Zulässigkeit der realen E-Dienstbedingungen, ein Wechsel des Besitzers und die mechanische Bewertung bleiben separat zu prüfen. `releaseProof=False`.
