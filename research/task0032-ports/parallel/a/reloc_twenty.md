# Bis zu 20 Restenden bei laufendem Status

Für die [fünf Eingänge nach Leerstand von C](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_reg.md)
sind 4, 11, 17, 20 und 9 Enden ab Reglereintritt R gemessen. In
diesen Aufnahmen ist der letzte RX-Dienst schon vor der ersten
Heiz-CLI abgeschlossen. Hier geht es um eine **andere Einteilung der
Interrupts** mit vergleichbarer Vordergrundarbeit. Für höchstens zwei
verbleibende Enden genügen in der folgenden Klasse bis zu 19 Enden
bei beliebiger erster Phase. Bei 20 genügen 164 Takte beim produktiven
X-Schritt, 298 beim Leerlauf. Bei C beträgt die erste Phase im Fall mit
20 Enden 137. Alle Zeiten in CPU-Takten bei 16 MHz, X44 Solo auf
[Arduino #3006 und Native #1442](reloc_pair.md).

## Bedingungen für die Übertragung

* R ist der Eintritt bei 0x3516a. Der aktuelle Timer1 unterbricht
  denselben Regler unmittelbar vor der ersten Heiz-CLI 0x2bcb0.
  s ist die offene Stelle in diesem Timer1 bei 0x2c49e oder die
  TX-Auswahl bei 0x2c07a. Freier RX bei R und s, alles bis s
  vollständig und ohne Verlust im Ring aufgenommen. Ab R noch n
  Abschlüsse der bekannten Sendefolge. Der erste kommt nach mindestens
  einem Takt. x ist sein Abstand einschließlich **aller** Zusatzpausen
  bis zum letzten Ende. Somit ist das Ende Nummer k+1 spätestens bei
  x + 640k. Kein Nachkredit in die gezählte Folge.
* Übertragbar sind die [beobachteten Vordergrundöffnungen](reloc_fg.md)
  oder eine Obermenge. Gleicher Weg bis zur CLI, keine künstliche
  Sperre, mindestens 6.690 eigene Takte, außerdem zehn ausstehende
  Bytes im TX-Ring schon bei R, intakte Freigabe und Hardware nach
  [den Sendebedingungen](grant_bound.md). Eine durch Wiederaufnahme
  nach RETI verdeckte Öffnung braucht eine eigene Auswahl. Sämtliche
  Dienste nach R beginnen neu. Bei verschachtelten Aufrufen zählt
  jeder nur mit seiner eigenen Arbeit.
* Durchgehendes COMPB-Raster 4.096, intakte Prioritäten und
  Quittungen, keine verlorenen Vergleiche. Timer1 läuft und hat
  Vorrang. Die ersten beiden Vergleiche werden spätestens bei
  +3.005 und +6.010 sichtbar. Bei 19 oder 20 Enden zusätzlich der
  dritte bis +9.015. Das gilt etwa bei Perioden bis 3.001 und vier
  Takten Phasenreserve je Intervall **ohne wirksame Verlängerung**.
  Eine Anhebung des TOP oder eine lange Bewegungsperiode verlangt
  eigene Prüfung. Bei R kein wartender Timer1, danach getrennte
  Quittungen, normale Freigabe und nur die sieben regulären Vektoren.
* [Produktiver X-Weg](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/x_pair.md):
  Mindestens 901 eigene Takte bis s bei neuer E-Freigabe, davor
  reguläre Timer1 mit je mindestens 285. [Leerlauf](reloc_grant.md):
  Sowohl der aktuelle wie die angerechneten früheren Aufrufe
  erreichen die Kadenzprüfung und 0x2c49e. Mindestens 339 bis s
  bzw. 517 für einen vollständigen früheren Aufruf. Die Anforderungen
  gehen über den bloßen Zustand einer leeren Queue hinaus.

## Warum der dritte Timer1 schon vorher arbeiten muss

[Der Prüfer](reloc_twenty.py) projiziert die tatsächlichen freien
Auswahlstellen auf eigene Vordergrundtakte. Es gibt 384 aufgezeichnete
positive Reglerwege mit solchen Markierungen. 18 Frühfälle ohne
Markierungen bleiben ausgenommen. Zwischen 6.660 und der Sperre sind
es mindestens 20 Öffnungen. Wir betrachten eine mittlere davon.
Dann ist auch der zweite Vergleich bereits seit mindestens 650 Takten
fällig gewesen. Die früheren Öffnungen erzwingen seine Bedienung.
Der Vordergrund läuft erst nach RETI weiter. Auch ein einzelner
übersprungener Befehl nach RETI kann die Gruppe nicht verdecken.

Bei höchstens neun bisherigen UDR-Schreiben bleiben vor 6.660 selbst
nach Abzug von 640 Anfangstakten und neun frei platzierbaren
640er-Intervallen mindestens 113 freie Stellen mit verfügbarem TX.
Nach Abzug der neun TX bleiben 104 weitere Auswahlen zu je mindestens
61 Takten. Damit sind schon 6.660 + 104 × 61 = 13.004 Takte vergangen.
Das reicht für das Ziel ohne jede weitere Anrechnung.

Andernfalls sind zehn TX zu je mindestens 74 beendet. Mit zwei
regulären früheren Timer1 sind damit mindestens 6.660 + 740 + 570
= 7.970 verstrichen. Bei 19 oder 20 Enden und x ≤ 640 sind bis
dahin zwölf Enden sichtbar. Wir lassen selbst drei offene in der
Hardware zu. Im Vordergrund gibt es keinen teilweise bedienten RX.
Die übrigen neun erfolgreichen Aufnahmen brauchen je 82 Takte.
Spätestens vor der neunten war mindestens ein COMPB zu 232 fällig
und wegen des Vorrangs schon bezahlt. Damit sind es mindestens
8.940, also mindestens 13 Enden und zehn bediente RX. Erneut
eingesetzt sind das **9.022**. Der dritte Timer1 muss damit
spätestens in den noch verbleibenden Öffnungen vor der CLI bedient
werden. Die vorläufigen Kosten werden jetzt verworfen.

## Wie viele Enden bleiben

Sind k Enden bei s abgearbeitet, gilt mit a als Preis eines
früheren Timer1, b bis s und j = 3 bzw. bei n ≤ 18 bereits j = 2

`s − R ≥ 6690 + 740 + ja + b + 82k + 232 max(0, floor(640(k−1)/4096))`.

Drei noch ausstehende Enden verlangen k ≤ n−3 und s − R < x + 640k.
Für n = 20 ist k = 17 maßgeblich. Bei X liegt die Mindestarbeit bei
11.044, im Leerlauf bei 11.178. Nach Abzug von 10.880 bleiben 164
und 298. Bei n = 19 erhöht sich beides um 558. Für die Beispiele
mit n ≤ 18 reichen schon die beiden früheren Aufrufe. Die Prüfung
zählt unabhängig alle Phasen bis 640 und k durch. Bereits der nächste
Takt hinter der jeweiligen Grenze wird durch diese Rechnung nicht
ausgeschlossen. Ein fehlender angerechneter TX reduziert sie um 74.

Damit ist unter diesen Bedingungen der Fall mit drittem altem Ende
ausgeschlossen. [Das folgende Paket](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/credit_next.md),
ein bereits vor s begonnener Rückstand und die Bedienung ab s
sind getrennte Fragen. Insbesondere gelten die 4.084 von D nur an
der produktiven X-Stelle mit passendem Eingang. Die fünf Messungen
von C belegen die Paketlage und die Vordergrunddauer. Sie belegen
keine der hypothetischen Unterbrechungen an s.

Wiederholung mit CPython, NumPy und Assertions. Argumente sind die
beiden geprüften Verzeichnisse mit je 21 Dateien aus [reloc_six](reloc_six.md)
und dem [Paarabgleich](reloc_bound.py).
