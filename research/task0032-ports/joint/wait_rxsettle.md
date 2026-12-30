# X44 · Empfang während des Aufwachens von E0

**Die UDR0-Frist gilt für Byteenden bis C + 899.866.** In den vier
Sendefolgen sind damit alle 440 V2-Bytes N15 bis N34 abgedeckt.
Die Eingangsdaten stammen aus Arduino #2995, C bei 120.474.342.
Der [Prüfer](wait_rxsettle.py) bindet die [vorige Rechnung](wait_rxwaiting.md)
und deren reguläres Profil. Er lässt ab dem dortigen Schnitt andere
Ankunftszeiten mit mindestens 640 Takten Abstand zu. Die Zuordnung
zu Paketen erfolgt erst nach der Zeitrechnung.

## Übergang bei Byte acht von N29

Die neue Rechnung beginnt bei +470.655. Alle vor +468.792
eingetroffenen Bytes sind bis +470.070 gelesen. Für die restlichen
schon erfassten Enden genügen 583 oder 499 Takte. Beim ersten neuen
Ende ist der Vorgänger also bereits gelesen. Der Rest eines alten
UART-Dienstes bleibt zulässig.

N15 ist [veröffentlicht](wait_rxwakeup.md), XYZ sind bereit und E0
schläft. Der erste reguläre Vergleich bei +471.154 fällt in die
Lesefrist von Byte acht bei +471.014. Bis +492.185 genügt selbst die
[Vordergrundkurve mit Temperaturdienst](wait_rxfront.md). In diesem
Abschnitt kosten COMPB höchstens 339 Takte, bei gleichzeitig möglichem
Überlauf zusammen höchstens 350. Die erste Lesung einer Folge liegt
bei höchstens **1.177** Takten. Damit ist N29 auch ohne den zusätzlichen
Nachweis der Rückkehr aus dem Temperaturdienst abgedeckt.

Für die folgenden ADC-Veröffentlichungen verwendet die Rechnung
die [Rückkehr nach B26979](wait_rxwakecut.md). Der [Vordergrund](wait_rxwakefg.md)
darf weiter periodische Aufgaben erledigen. Der Ring ist belegt.
E-Saldo, Vorhalt und Z-Rest bleiben null. Bei jeder Wiederaufnahme
des Vordergrunds ist der aktive Zeiger null. Kein COMPA, normale
UART-Register und vollständige Interrupt-Rückkehr. Die
[Timer0-Bedingungen](wait_rxthermal20.md) gelten einschließlich
ruhender Tasten und X24 aus. Die Rechnung verwendet die breiteren
Preise ohne Einschränkung auf eine bestimmte Heizanforderung.

## Warum Timer1 erneut kommen darf

Der [Weckpfad](wait_rxwakepath.md) hat mindestens 59 garantierte
Öffnungen. Bis zur Auswahl des höchstpriorisierten Timer1 reichen
498 Takte anderer Dienst und 392 + 6 Takte Vordergrund. Nach
weiteren 163 Takten ist TOP 61.000 geschrieben, vor dem kleinsten
alten TOP 2.000. Auch mit 60 Einschüben zu je 498 und 770 eigenen
Takten bleibt der Aufruf einschließlich Auswahl unter dem vorläufigen
TOP. Nach der letzten Öffnung folgen höchstens 141 eigene Takte.
Die TCNT1-Probe liegt darin. TOP ist mindestens 2.000 und mindestens
der gelesene Wert plus 160. Es gibt vor RETI kein neues Flag und
keinen neuen Rest. Dieses Argument beginnt mit dem letzten langen
TOP und gilt induktiv für alle erfolglosen Versuche bis +901.785.

Für eine engere Laufzeitgrenze ab Auswahl genügen bei einer
Fensterlänge L folgende Anzahlen. Auch ein nur begonnener Dienst
wird voll gezählt.

* [RX](wait_activequota.md) höchstens 4 + ⌊L / 640⌋, einschließlich
  drei früherer fertiger Bytes.
* [TX](wait_activefirst.md) ebenfalls höchstens 4 + ⌊L / 640⌋.
  Bis zu zwei Schreibplätze sind anfangs frei. Ein weiterer wird
  je Übertragungsende frei. Ein leerer Aufruf schaltet die Quelle
  ab. Während Timer1 kann der Vordergrund sie nicht neu einschalten.
* COMPB und Überlauf je 2 + ⌊L / Raster⌋, einschließlich eines
  alten Flags und einer neuen Anforderung am Anfang.

Bei L = 3.421 reichen 770 + 9 × (84 + 82) + 2 × 498 + 2 × 80 =
3.420 Takte bis RETI. Der erste Aufruf ist damit vor O7380 bei
+475.802 beendet. Er schreibt den Weckzeitpunkt 7.556 ms. Spätere
TOP-Anhebungen sind zulässig. Die Rechnung benötigt weder eine
feste Phase noch genau 215 Wiederholungen.

## Empfang und Timer0

Bei einer durchgehend offenen Anforderung erfasst die Rechnung
entweder die Auswahl im laufenden Timer1 oder dessen Rückkehr,
den Vordergrund und höchstens einen frischen Timer1. Sie verteilt
alle vorher verdrängten Öffnungen auf die drei Abschnitte. Bei
null bis vier Verdrängungen ergeben sich 554, 556, 561, 617 und
619 eigene Takte. Ein frischer Aufruf kann vor der Auswahl nicht
zurückkehren. Die 84 Takte Anfangsrest decken auch den Anschnitt
ohne laufenden Dienst ab.

Damit kosten COMPB bis zum RETI höchstens 1.136, Überläufe mit
möglichem COMPB höchstens 1.218 ab Flag. Das erhält das Raster und
die warme ADC-Probe bis zur ersten denkbaren Abweichung. Für die
gesamte Folge reicht ein Fenster von 1.218 + 1.919 − 33 = 3.104
Takten für die konkurrierenden Flagzeiten. Vor einer RX-Auswahl
konkurrieren also höchstens ein COMPB und ein Überlauf. Die
105 COMPB umfassen B27008, B27040, B27072 und B27104 mit
ADC-Veröffentlichung sowie den Heizrahmen bei B27009.

| Lesung bei ununterbrochenem Rückstand | Takte ab erstem Ende | Grenze |
|---|---:|---:|
| Erste | 1.256 | 1.279 |
| Zweite | 1.394 | 1.919 |
| Dritte | 1.478 | 1.919 |

Gleichstand von vorheriger Lesung und neuem Ende zählt als
Fortsetzung. Die dritte Lesung kommt vor dem frühesten vierten
Ende. Für die letzte neue Folge sind vorsorglich 1.919 Takte
vor der frühestmöglichen Freigabe reserviert. Keine Aussage über
spätere Schritte, andere Vorläufe oder das Gerät.

Die sechs Ergebniszeilen samt LF in der angegebenen Reihenfolge
verwenden, mit aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_rxsettle_test
python3 -B joint/wait_rxsettle.py "$W/observe4" "$WAITING" "$WAKEUP" "$WAKEHEAD" "$WAKEPATH" "$THERMAL20" "$WAKEFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`5ec10edb069fc984ba8438bcb64d7ff4d5bf5d7a1cbcfa75aa2c85f463819a26`.
