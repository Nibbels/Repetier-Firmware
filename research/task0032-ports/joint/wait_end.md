# X44 · Die letzten E-Rückschritte vor der Heizfreigabe

**Bei einem regulären stehenden X-Ende bleiben unter den
folgenden Bedingungen höchstens drei E-Rückschritte offen.** Ist
der Vorhalt spätestens zum elften Z-Vergleich freigegeben, endet
auch der dritte Pulsdienst vor dem Heizaufruf. Bei festem
E-Intervall 36 liegt seine späteste Rückkehr bei **−555**.
Selbst die gröbere Rechnung mit 262 Takten je COMPA ergibt −277.
Damit fehlt eine Voraussetzung des [vorbereiteten
Verlustfalls](wait_prior.md) unabhängig von den Antwortzeichen.

Der [Prüfer](wait_end.py) verwendet zwei getrennte Zeitabschnitte.
Der erste begrenzt den Saldo am Segmentende. Der zweite setzt erst
bei −17.966 ein. Dazwischen darf Zeit verstreichen, solange sich
der Betrag bei unverändertem Besitzer nur durch die Ausführung
bestehender Aufträge verkleinert. Keine weiteren Grundbuchungen,
Vorhaltänderungen, Richtungsrücksetzungen, Entleerungen oder
Eingriffe bis zum betrachteten Empfang. Kein nahtloser Übergang
zur nächsten Bewegung. Ein bloßer Zeilenwechsel reicht nicht aus.

## Am stehenden Ende

Es gelten die [Bedingungen der letzten X-Periode](wait_forward.md)
und die [E-Dienstfristen](../advance/interval.md) ab ausgeglichener
Bilanz mit Advance und festem I von 36 bis 40. Für die Zählung
gelten ferner die [gekoppelten Raten](../solo_block_service.md).
Alle produktiven Linien haben mindestens zwei X-Schritte. Die
tatsächlichen Grundbuchungen einschließlich ECMP gehen nur vorwärts.
Ihre Werte werden für die Rückrichtung vorsichtshalber mit null
angesetzt. Die Energie ändert sich über einen X-Schritt einschließlich
Übergang um höchstens 480.000. Die letzte innere Änderung ist
auf 457.140 begrenzt. Die Geschwindigkeiten und die Vorhaltberechnung
folgen dem verknüpften X-Pfad mit höchstens 14.939 Schritten/s und
Faktor höchstens 152. Kein zusätzlicher Vorhalt zwischen den
geprüften Aktualisierungen.

Betrachte die letzte ununterbrochene Folge mit mindestens zwei
offenen Rückschritten bis zur Freigabe. Fehlt sie, bleibt höchstens
einer. Sie kann nur durch eine Buchung beginnen. Unmittelbar davor
war es höchstens einer. Über alle weiteren Buchungen heben sich
die inneren Vorhaltänderungen auf. Nach Freigabe ist der Vorhalt
null. Der vorige Vorhalt h begrenzt daher den gesamten Zuwachs.
Bei d noch folgenden X-Flanken ab Folgenbeginn gilt

* höchstens v = min(14.939, ⌊√((d + 1) × 480.000)⌋) für die frühere Rate,
* h ≤ min(34, ⌈152 v / 65.536⌉),
* mindestens max(0, ⌈(t − 19.585) / B⌉) bereits ausgeführte Pulse in t
  Takten mit B = 4.234 + (I + 2) × 64. Ein Puls genau an der Grenze
  wird nicht abgezogen.

Die Obergrenze ist eins plus h abzüglich dieser Pulse. Für d = 0
ist h höchstens zwei. Bei d = 1 ist h höchstens drei. Von der
vorletzten Flanke bis zur inneren Veröffentlichung verstreichen
höchstens 19.551 Takte. Bis zur letzten Flanke bleiben daher
mindestens 47.338 − 19.551 = 27.787.

Bei d ≥ 2 zählt die vollständige letzte Periode. Weitere innere
Abstände in Entfernung k von der letzten Flanke kosten mindestens
⌈16.000.000 / min(14.939, ⌊√(480.000 k)⌋)⌉. Von den Positionen
1 bis d − 1 darf kein Zeilenwechsel Position 1 löschen oder zwei
aufeinanderfolgende Positionen treffen. Die teuersten zulässigen
Streichungen sind deshalb 2, 4, 6 und so weiter. Die Rechnung
prüft d bis 512. Dort sind schon 537.708 Takte belegt. Für größere
d genügt der feste Deckel 34. Die [Tests](wait_end_test.py)
vergleichen alle zulässigen Streichungen der ersten 13 Positionen.

| Beginn der Folge | Obergrenze am Ende |
|---|---:|
| Erst bei Freigabe | 3 |
| Nach vorletzter Flanke | 2 |
| Früher | Keine bis zur Freigabe durchgehende Folge mit Betrag ab zwei |

Ein einziger gehaltener Gegenschritt darf beliebig lange stehen.
Ohne neue Anforderung oder Entleerung entsteht daraus kein Puls.
Für die positive Richtung gilt zusätzlich der
[separate Vorwärtsnachweis](wait_forward.md).

## Sechs Vergleiche ohne Z-Flanke

Vorausgesetzt sind die [fünf früheren Vergleiche](wait_zbound.md)
und das gleiche Warten bei −2.961. Beim elften Vergleich ist kein
älteres B und kein Timer1 aktiv oder offen. Mit 381 statt 163 als
größter Vordergrundlücke und [höchstens 423 für B](wait_counts.md)
statt 691 sinkt die pauschale Verzögerung von 1.934 auf 1.884.
Schon ab Vergleich 15 gilt wieder die 163er-Grenze. Das B bei
−5.376 ist nach der [Übergangsrechnung](wait_bridge.md) bis −3.355
vorbei. Nummer 16 sieht kein früheres B oder O mehr. Bis zur
letzten Öffnung passen höchstens 434 + 1.884 Takte. Nach Abzug
eines A bleiben 2.087 und damit zu wenig für ein zweites A.
Selbst mit 1.042 eigenen Takten endet der Aufruf bis −35.
Das setzt **keinen E-Puls bei −1.785 bis −1.720 voraus**.

Die E-Uhr muss gültig aktiviert sein, sofern noch ein ausführbarer
Auftrag besteht. Es gelten die [Restzeit- und Schutzbedingungen](../advance/interval.md),
bereites E0, ein sichtbares A-Flag bis zur Bedienung und reguläre
Rückwege. Ohne aktive Uhr und ohne erneute Freigabe ist kein
weiterer Puls möglich. Der Saldo bezieht sich bei laufendem A auf
vollständige Übergaben, nie auf einen halb geschriebenen Wert.

Ab einem fälligen A bis zur Auswahl genügen 423 Takte für einen
laufenden niedrigeren Dienst, 608 für das gesperrte Ende von
Timer1, 163 bis zur nächsten Vordergrundauswahl und 165 bis zur
ersten Öffnung eines frischen Timer1. Innerhalb eines Timer1
liegen die Öffnungen höchstens 197 eigene Takte auseinander. Kein
weiterer niedrigerer Dienst hat Vorrang. In der gesamten Folge
ist **eine** längere Vordergrundlücke von höchstens 381 zugelassen.
Sie kostet einmal 218 zusätzlich. Das gilt auch beim Anschnitt des
Reglerwegs. Die [neun Verläufe](wait_supply.md) erfüllen diese
Bedingung innerhalb des Reglers.

* Bei positivem Restwort und aktiver Maske wurde das alte Ziel
  behalten. Das Flag ist schon fällig oder folgt innerhalb von
  128 Takten, vor der ersten Öffnung bei 165. Am Vergleich 11
  bleiben vor Timer1 höchstens 111 Takte Restdienst. Daher reichen
  111 + 163 + 165 + 156 + 9 = 604 Takte für diesen Wartefall.
* Ein gerade laufendes A beendet seine Übergabe innerhalb von
  262 Takten und hinterlässt Restwort null. Auch ohne diesen
  Anschnitt darf die erste volle Wartezeit 42 Timer0-Ticks kosten.
  Bei unveränderter Richtung kann der Richtungsdienst entfallen.
* Jeder weitere Aufruf bekommt 1.359 Takte bis zur Auswahl,
  seine eigene Zeit und zusätzlich neun Takte für die
  Vergleichsfreigabe. Bis zur Richtung und zum ersten Puls sind
  jeweils 42 Ticks zugelassen. Nach einem Puls genügen I + 2.
  Jeder Tick kostet 64 Takte.

Die vier X44-Bilder stimmen bei 168 vorbereiteten Zuständen je
Bild an 173 Adressen überein. Das Prüfsystem setzt vor dem
Vektorsprung sieben Takte an. Für den [wachen AVR](timer.md)
gelten fünf. Damit kosten Warten, Richtung und Puls 156, 183 und
231. Der Prüfer zählt noch einen Takt Reserve am Ende.

| Festes I | Ende des zweiten Pulsdienstes spätestens | Ende des dritten spätestens |
|---|---:|---:|
| 36 | −4.586 | −555 |
| 37 | −4.522 | −427 |
| 38 | −4.458 | −299 |
| 39 | −4.394 | −171 |
| 40 | −4.330 | −43 |

Diese Fristen gelten für ausführbare Pulse. Bei kleinerem Saldo
endet die Pulsfolge früher. Ein späterer leerer COMPA ist möglich.

## Nachprüfung

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions erhält `joint/wait_end.py` Quellstand und vier Archive
in der Reihenfolge 2995, 1431, 3000, 1436. Die sortierte JSON-Zeile
mit LF hat SHA-256
`7112486b2493870963c544e7ad612ce6aa5a9b391c47f6d522cd27473f3c1192`.
Der [gemeinsame Prüfer](wait_history.md) verwendet dieselben
geprüften Bewegungsdaten. Andere Haltepositionen, Raten, negative
Grundbuchungen und neu gestartete E-Dienste bleiben offen.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
