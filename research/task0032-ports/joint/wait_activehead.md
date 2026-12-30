# X44 · Die 201-ms-Frist ohne Mindestabstand für Timer1

**Ohne die Ausgabe von `wait` reichen 72 ms. Mit Ausgabe genügt
eine Gesamtgrenze von 2.377.308 Takten für höchstens 393 Timer1 samt
Zusatzkosten.** Der [Prüfer](wait_activehead.py) benötigt weder die
frühere Annahme von 1.570 Takten je Aufruf noch eine Grenze für die
Pause zwischen zwei Parserbesuchen.

Es gelten #2995, die Voraussetzungen für [vollständige Pakete](wait_activeparse.md)
und [Teilpakete](wait_activepartial.md). Insbesondere genau 640 Takte
zwischen den Byteenden im Paket, richtige Reihenfolge, Empfang bis
1.279, Veröffentlichung ohne Verlust und keine fremden Bytes. Dazu
die [Dienstgrenzen](wait_activequota.md), die
[Sendebedingungen](wait_activecharge.md) und die
[verknüpfte Ausgabe](wait_activestamp.md) ohne weitere Schreiber.
Die Rechnung setzt mindestens 130 Takte je vollständigem Timer1 voraus.
Sie zählt außer seiner Eigenzeit **231 Takte je Ausführung von
`0x2ee72`**. Auch ein nur angeschnittener Timer1 darf mit allen
seinen Kosten und Freigaben gerechnet werden.

## Ein Präfix ohne RX

Betrachte den ersten Aufruf mit Entnahme aus dem neuen Paket. Liegt
dessen erstes Byteende vor der Zeitprobe, ist die Bedingung bereits
erfüllt. Sonst kann bis unmittelbar davor kein RX eintreten. Frühere
Pakete sind bereits vollständig entnommen. Das nächste Byte ist noch
nicht fertig. Das gilt auch, wenn der Vordergrund nach der Probe
stark verzögert wird.

Angenommen, dieses erste Byteende läge später als 3.163.694 Takte nach
dem Beginn der Probe bei `0x8b58`. Bis zu dieser Grenze ist auch keine
positive Kopfprobe möglich. Der Weg zu ihr steht fest, weil der
betrachtete Aufruf später wirklich entnimmt. Wir zählen sein Präfix
bis zur Grenze, auch wenn sie in einen Dienst fällt.

## Wie viele Timer1 können eintreten?

Ein Vordergrundbefehl samt gegebenenfalls vorausgehendem Interrupt
bildet eine Position. Wegen der Wiederaufnahme nach RETI gehört
höchstens ein Timer1 dazu. Der Parser erlaubt vier Positionen bis zur
ersten oder 61 bis zur zweiten Probe ohne Ausgabe. Rechnet man mit
den 12.925 Takten aus dem geschlossenen Einzelschrittgraphen plus zehn
für den Eintritt und bis zu drei Freigaben, bleiben die Altersgrenzen
bei acht bzw. 72 ms. Die zugehörigen Graphgrenzen sind getrennte
Voraussetzungen für den Einsatz dieser Werte.

Bei `wait` sind es 72 Positionen zuzüglich 45 im Textaufruf und sechs
Byteausgaben. Die gesperrten acht Takte der vier LDS und das OUT am
Anfang sind im Parserpreis von 131 Takten enthalten. Die 72 × 5
enthalten diesen Preis bereits. Pro Byte ergeben sich folgende
Beiträge.

| Abschnitt | Positionen bis |
|---|---:|
| Bis zur ersten Schleifenprobe, alternativ direkte Buchung | 9 |
| Über die Grenze von 641 Takten laufende Position | 1 |
| Erster TX oder am Präfixende angeschnittene Position | 1 |
| Rest nach einer inzwischen veralteten vollen Probe | 6 |
| Erfolgreiche Probe samt Sprung | 3 |
| Veröffentlichung, Freigabe und RET | 20 |

Die zwei gesondert berechneten Teile der vollen Schleife enden jeweils
an einer Vordergrundgrenze. Sie umfassen ausschließlich ganze Positionen
ohne TX. Ist das Präfix schon früher zu Ende, reicht der entsprechende
Anfang. Fällt ein TX in eine Position, zählt der gesamte zugehörige
Timer1 in der Tabelle, auch bei mehreren verschachtelten TX.

1. Bis einschließlich Takt 641 ab der ersten Schleifenprobe passen
   höchstens vier vollständige Timer1. Die Eigenzeit des Vordergrunds
   setzen wir vorsorglich mit den gesamten 641 Takten an.
2. Nach dieser Grenze ist UDR sichtbar frei. Solange TX fehlt, bleiben
   höchstens 97 ganze Positionen. Mit A, B und Überlauf ohne RX liefert
   die Rechnung über offene Stellen höchstens 6.967 Takte. Für diese
   Dauer genügen acht vorrangige Dienste vor dem Zuschlag für
   Neufreigaben. Jeder vollständige Timer1 braucht mindestens vier
   solche Stellen nach Abzug der Freigaben. Also höchstens zwei Timer1.
   Die Vordergrundzeit beträgt höchstens 97 × 5.

Damit ergeben sich 72 + 45 + 6 × 40 = 357 normale Positionen und
höchstens 357 + 6 × (4 + 2) = **393 Timer1**. Die beiden Abschnitte
dienen nur zum Zählen. Die Dienste werden über das gesamte Präfix
ein einziges Mal abgerechnet.

## Widerspruch an der Frist

Mit höchstens 76 TX zu je 84 Takten betragen die festen Kosten
`357 × 5 + 6 × (641 + 97 × 5) + 76 × 84 = 14.925`. Dazu kommen
die Summen für A, B und Überlauf bei 3.163.694, diesmal ohne erneuten
Zuschlag für die schon Timer1 zugeordneten Freigaben. Für die
393 Aufrufe bleiben 2.377.308 Takte, damit die Summe **mindestens
einen Takt unter** dem angenommenen Präfixende bleibt. Somit muss
das erste Byte rechtzeitig enden. Für den Rest des Pakets bleiben
14.801 Takte bis zur Übernahme des letzten Bytes. Der Übergang
auf 201 ms ist ausgeschlossen. Eine kleinere belegte Gesamtsumme
erlaubt wiederholtes Einsetzen ab der Obergrenze für das erste
Byteende. Sie ist keine Vorgabe für einen neuen UART-Takt.

```sh
python3 -B -m unittest joint.wait_activehead_test
python3 -B joint/wait_activehead.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt LF
`9c10f1a66ddd1ae20acd984c147189a51c9355bddfe79f2bd8f8d8a7ff9255df`.
