# X44 · Timer1 und COMPA im Inneren von N16

**X1403 bucht einen positiven E-Grundschritt.** Die 30 Schritte
bis einschließlich X1432 benötigen höchstens 2.120 eigene Takte
je Timer1-Dienst. Zwischen dem Flag von X1403 und dem von X1433
liegen 214.519 bis 516.763 Takte. X1433 selbst ist der nächste
Segmentabschluss und bleibt offen.

Der [Prüfer](wait_rxn16.py) setzt den [Übergang von N15](wait_rxjoin.md)
auf Arduino #2995 fort. Die beiden Vorhaltspulse und der Sperrdienst
müssen vor X1403 abgeschlossen sein. Beim Eintritt beträgt der
Saldo null, der Vorhalt zwei und die Richtung ist positiv.
Der aktive Eintrag bleibt in Platz 21, die Skala null, die
Austrittsenergie 3.037² und der Bremshorizont 21. Es gelten
weiterhin die normalen Eingabe- und Betriebsbedingungen, freie
X-Fahrt, keine externe Bremsung, keine Sperre, kein Drain und
kein zusätzlicher COMPA-Start im Vordergrund.

## Bewegung und Buchungen

X geht von 30 auf 60. Der positive DIR-Pegel wird bei `0x2d5be`
als gelöschtes Bit gelesen, damit führt der Weg über `0x2d5c2`.
Die Primärphase bleibt bei 15. Y steht auf null, Z auf 256. Die
[Auftragsgeometrie](wait_job.py) liefert bis X = 61 durchgehend
Höhe null. Wie bei [N15](wait_rxwakez.md) fehlt auch im geprüften
Eintrag von N16 das Bit für die erste Schicht. Die Rechnung verlangt
weiterhin ausgeglichenes Z, unveränderte Versätze und ECMP null.

Für die laufende Nummer i ab eins in N16 liegt am Anfang die
Energie `min(3.037², 987² + i × 457.140)` vor. Die Reservierung
erreicht die Höchstenergie. Daher bleibt die Addition bis zur
Sättigung bei `0x2cde2` auch mit weniger als 21 Restschritten
zulässig. X1420 bereitet erstmals 3.037 vor. X1421 berechnet die
Periode erneut, weil sich die erreichte Rate noch von der vorigen
unterscheidet. Ab X1422 erlaubt `0x2dd48` die Wiederverwendung
trotz kurzem Rest. Der Abstand sinkt von 12.452 auf 5.269 Takte.
Alle Wege nutzen den langen Timer1-Abschluss.

| Ursache | Schritte | Ende der TCNT0-Lesung ab Auswahl | Öffnung nach Freigabe |
|---|---|---:|---:|
| Grundschritt | X1403, X1413, X1423 | 527–577 | 80–88 |
| Höherer Vorhalt | X1404, X1407, X1411, X1416 | 916–966 | 8 |

Die E-Phase sinkt um drei und erhält bei negativem Ergebnis 31
zurück. Der Vorhalt ist der ganzzahlige Anteil der erreichten
Rate mal 147 geteilt durch 65.536. Er steigt nur einzeln und
bleibt nach X1416 bei sechs. Beide Buchungsarten treffen nie
zusammen. Die Grundschritte starten COMPA vor dem X-Anker, die
Vorhaltsschritte danach. Der Puls kostet 231 Takte, der folgende
Sperrdienst 145.

## Gebundene Timer1-Wege

Die Paare stehen für ein erhaltenes und ein neu gesetztes OCR0A.
Bei Schritten ohne Buchung lässt der Graph auch einen laufenden
COMPA-Zyklus zu. Für die garantierten Öffnungen zählt die nur
für COMPA vorgesehene Stelle bei `0xe7ba` nicht.

| Schrittart | Ankerbeginn | Probe spätestens | OCR1A fertig | RETI fertig |
|---|---:|---:|---:|---:|
| X1403 und X1413 | 684–742 / 702–760 | 1.987 / 2.005 | 2.001 / 2.019 | 2.102 / 2.120 |
| Vorhalt | 572–622 | 1.937 / 1.955 | 1.951 / 1.969 | 2.052 / 2.070 |
| Sonstige bis X1421 | 572–626 | 1.872 | 1.886 | 1.987 |
| X1423 | 684–742 / 702–760 | 1.383 / 1.401 | 1.397 / 1.415 | 1.498 / 1.516 |
| Sonstige ab X1422 | 572–626 | 1.267 | 1.281 | 1.382 |

## Abstand der COMPA-Folgen

Vorausgesetzt sind der [belegte Ring](wait_rxmotionfg.md) und die
[Dienstbedingungen](wait_rxsecondservice.md) mit gültiger
Heizfreigabe, freien Heizvergleichen bei der COMPA-Probe und
ohne Timer3-Umlauf. Der vorherige Timer1-Dienst ist bei Beginn
der Rechnung beendet. Für null bis vier verdrängte Stellen
ergeben die acht Graphen 777, 779, 887, 956 und 1.013 Takte.
Damit gelten 1.599 bis zur COMPA-Auswahl, 1.917 bis zum Ende von
COMPB und 2.109 bis zum Ende des Überlaufs. In jedem Timer1
gibt es höchstens eine Freigabe. Die Rechnung für 9.800 Takte
liefert 9.429 bis RETI ab Auswahl. Bis zur Auswahl sind es
höchstens 1.220. Die [Intervallprüfung](wait_rxcruisetimer.md)
prüft für jeden Schritt die vorläufige und endgültige Umschaltung.

Die folgenden Grenzen gelten bis zum ersten möglichen Verstoß
gegen die Antwortzeit oder den Mindestabstand. Ab jeder
[TCNT0-Lesung](wait_rxcruisea.md) endet der Sperrdienst nach
höchstens 6.096 Takten. Die Rechnung nutzt die kürzeste Restzeit
bis RETI und alle vollständig dazwischenliegenden X-Intervalle.
Bei X1403 liegt die Lesung mindestens 107 Takte vor dem Anker,
daher reichen schon die 12.555 Takte bis zum nächsten Flag.

Am knappsten ist X1411 bis X1413. Bis RETI bleiben mindestens
772 eigene Takte. Für X1412 kommen mindestens 6.662 + 572 − 4
hinzu. Das ergibt 8.002 Takte bis zum Flag und 1.906 Takte
Reserve nach dem Sperrdienst. Dessen Auswahl liegt 145 Takte
vor RETI. Bis zur nächsten Lesung vergehen ab Flag mindestens
527 Takte abzüglich vier Takten Reserve. So bleiben auch beim
Neustart mindestens **2.574 Takte zwischen Auswahlen**. Das
übersteigt die benötigten 2.470. Innerhalb einer Freigabe gilt
der [reguläre Mindestabstand](wait_activequota.md). Nach X1423
sind bis X1433 mindestens 53.434 Takte verfügbar.

Die Aussage ist relativ zum ersten Flag. Sie setzt eine gültige
Vorgeschichte, die genannten UART- und Zeitbedingungen und einen
hinreichenden Prüfhorizont voraus. Die RX-Frist selbst bleibt
gesondert nachzuweisen.

## Wiederholung

720 Ausführungsproben vergleichen alle Schritte mit den Graphen.
Die [Tests](wait_rxn16_test.py) prüfen auch ein zu kurzes
Neustartintervall und eine zu späte COMPA-Auswahl.

```sh
python3 -B -m unittest joint.wait_rxn16_test joint.wait_rxjoin_test
python3 -B joint/wait_rxn16.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`47033cd67f4706e5a43cebc7c6e63568763620d4314c5f21072bb255c817dc6a`.
Keine Hardwarefreigabe.
