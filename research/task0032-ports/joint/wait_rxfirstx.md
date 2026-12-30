# X44 · Erste X-Flanke von N15 und Folgetermine

**Der erste produktive Timer1-Dienst bucht einen positiven E-Schritt.
COMPA bleibt aus.** Bei freiem X-Endschalter beginnt der Befehl für
die X-Flanke nach 660 bis 718 eigenen Takten ab Auswahl. Der nächste
angeforderte TOP ist der gelesene Zählerstand plus 19.608. Timer1
braucht bis einschließlich RETI höchstens 2.142 eigene Takte.

Der [Prüfer](wait_rxfirstx.py) untersucht die Schritte 1 bis 350 nach
der [erfolgreichen Aktivierung](wait_rxwakesuccess.md) auf Arduino
#2995. Die Aussagen gelten jeweils unter den folgenden Bedingungen.
Sie setzen keine aufgezeichneten Ankunfts- oder Auswahlzeiten nach
der Aktivierung voraus.

## Eintritt und Erhaltung des Zustands

* Der [gebundene Schnitt](wait_rxwakeup.md) bei C + 77.695 liefert
  X = 1.432, Y = 0, Z = 256, die Lage des Eintrags im Ringplatz 20,
  E-Richtung null, beide E-Salden null, kein Drain, Advance aktiv und
  E-Intervall 36. E0 ist dort noch gesperrt. Ab der erfolgreichen
  Aktivierung sind XYZ und E0 bereit, E ist freigegeben. Die
  Bedingungen der Aktivierung gelten weiter, insbesondere gesunder
  Betrieb ohne Drucksperre, Heizungsfehler, Direktauftrag, Pause,
  Bremsung, Verwerfung oder Abschaltung. Bei jedem Eintritt ist
  `stepperWait` null. Der aktive Eintrag bleibt N15.
* Negative X-Richtung liegt am Eingang des Richtungsbits an. XMIN
  bleibt frei. Motor- und Sollposition gehen bei jedem Schritt um
  eins zurück und bleiben unter der positiven Grenze 35.047.
  Es gibt keinen Überfahrrest. Die X-Phase startet bei 701.
  Das Abziehen und anschließende Addieren von je 1.402 erhält die
  Phase. Y und Z stehen nominal. Die X-Flanke bei `0x2d65e`
  und das Rücksetzen bei `0x2d960` sind zwingende Knoten.
* Die [Auftragsgeometrie](wait_job.py) ergibt auf dem gesamten Weg
  bis X = 30 die lokale Höhe null. Die Schichthöhe liegt bei oder
  unter dem Beginn der Ausblendung. Die Berechnung des
  Extrusionszuschlags liefert null. Verhältnis und Rest sind schon
  am Schnitt null. Für die Z-Korrektur ist weiterhin ein
  ausgeglichener Zustand erforderlich. Insbesondere darf kein
  Sense-Offset das Ziel verändern. Die Geometrie allein schließt
  eine solche Änderung während der Bewegung nicht aus.
* Der gespeicherte DMS-Geschwindigkeitsanteil bei `0x346` ist null,
  der Faktor eins und die Intervallskala null. Bei unverändertem
  Profil hält auch die Auswertung neuer Proben den Faktor bei eins.
  Der reguläre G1-Strom ändert das Profil nicht. Ein nichtneutraler
  Verlauf bräuchte eine andere Rechnung.

## Warum der erste E-Schritt noch keinen Timer startet

Die E-Phase beginnt bei null. Bereits das erste Abziehen von vier
unterschreitet null. Nach dem Ausgleich beträgt die Phase 1.398.
Nach Schritt k bis einschließlich 350 ist sie 1.402 − 4k. Bei
Schritt 350 bleiben zwei Einheiten, erst Schritt 351 unterschreitet
wieder null. Die Salden liegen innerhalb der Reservierung für zwei
Basisschritte.

Der erste Dienst schreibt bei `0x2d450` den Saldo +1. Er ruft bei
`0x2d45a` den Startversuch auf. Die gespeicherte Richtung null
weicht vom Vorwärtsauftrag ab. Bei aktivem Advance scheitert die
Mengenprüfung für +1 und ohne Drain springt `0x2ee0c` direkt zum
Rücksprung bei `0x2ee76`. Der Ausgang `0x2ee72` bleibt unerreichbar.
Die Varianten der positiven Beobachtung bei `0x2d468` bleiben im
Graphen. Bei `0x2d494` ist kein Zuschlag fällig. Auch der
Advance-Vorhalt bleibt null, da selbst 14.939 × 3 = 44.817 unter
65.536 liegt. Der Vergleich bei `0x2ee86` ändert den Saldo daher
nicht.

Es gilt der [reguläre Vordergrund](wait_rxmotionfg.md) ohne weitere
Freigabe von COMPA und ohne Änderung von Richtung oder E-Intervall.
Der belegte Ring verhindert ein Leeren durch M400. Schritt 351
dient als Gegenprobe mit Saldo +2 und gesetztem Freigabebit.
Seine Laufzeit ist hier nicht enthalten.

## Zeit bis zum nächsten Vergleich

Für Schritt k beträgt die übernommene Energie k × 457.140. Der
Rest bleibt größer als der Bremshorizont 489 und die Energie der
nächsten Grenze kleiner als 14.939². Der Vergleich mit der
Austrittsenergie bei `0x2cdb2` bleibt in beiden Richtungen offen.
Die abgerundeten Wurzeln r(k) steigen streng, daher kann der
vorherige Abstand bei `0x2dcea` nicht wiederverwendet werden.
`period(k)` liefert aufgerundet 32.000.000 / (r(k) + r(k+1)).
Die ersten beiden Werte sind 19.608 und 15.045, der letzte ist 1.265.

Der Anker A ist die TCNT1-Lesung bei `0x2d694` nach dem X-Impuls.
Der Rückgabewert A + `period(k)` muss unter 65.280 bleiben.
Ab 3.000 gilt die lange Variante, darunter die kurze. Solange der
Zähler ohne weitere Rücksetzung ab dem auslösenden Flag zählt,
erreicht A mindestens die eigenen Takte bis zum Beginn des Lesens.
Damit ist die lange Variante mindestens bis Schritt 94 erzwungen.
Spätere Schritte können bei verzögerter Auswahl oder Unterbrechungen
ebenfalls lang sein.

Für die Übertragung auf die Flagfolge muss der alte TOP bis zur
vorläufigen Umschaltung auf 61.000 halten. Es darf bis zur endgültigen
Programmierung kein Vergleich dazwischenliegen. Ohne Anhebung des
angeforderten TOP folgt das nächste Flag nach A + `period(k)` + 1
Takten ab dem auslösenden Flag. Beim ersten Schritt sind das
mindestens 20.298 Takte. Der Schutz am Ende setzt den TOP
gegebenenfalls auf die spätere TCNT1-Probe plus 128 (lang) bzw.
160 (kurz). Dafür darf die Addition nicht überlaufen. Diese
Anhebung kann den Termin nur verzögern. Bereits anstehende Flags
und aufgeteilte Aufträge erfordern eine gesonderte Prüfung.

## Eigene Takte im verknüpften Programm

Alle Zeiten ab Auswahl enthalten acht Takte für Eintritt und Sprung.
Bei der X-Flanke und beiden TCNT1-Lesungen bezeichnet der Zeitpunkt
den Beginn des Befehls. Bei OCR1A ist das Schreiben abgeschlossen.
Ab Anker und ab Probe schließen die Restzeiten den jeweiligen
Lesebefehl ein. Zeiten verdrängender Dienste kommen hinzu.

| Messpunkt | X1 | X2 bis X350 lang | X2 bis X350 kurz |
|---|---:|---:|---:|
| Vorläufiger TOP geschrieben | 163 | 163 | 163 |
| X-Flanke | 660–718 | 546–596 | 546–596 |
| Anker | 689–747 | 575–625 | 575–625 |
| Letzte Öffnung spätestens | 1.927 | 1.805 | 1.804 |
| TCNT1-Probe spätestens | 2.027 | 1.905 | 1.805 |
| OCR1A geschrieben spätestens | 2.041 | 1.919 | 1.819 |
| RETI abgeschlossen spätestens | 2.142 | 2.020 | 1.911 |
| Ab Anker bis RETI höchstens | 1.395 | 1.395 | 1.286 |
| Ab Probe bis RETI höchstens | 115 | 115 | 106 |
| Ab fertigem Schreiben bis RETI höchstens | 101 | 101 | 92 |
| Anzahl der Öffnungen | 457–763 | 430–758 | 429–757 |

Die letzte Öffnung liegt auf dem langen Weg vor `0xe802`, auf
dem kurzen vor `0xe8f8`. Danach ist keine weitere Auswahl möglich.
Die [Öffnungskurven](wait_rxwarm.md) zählen bei einem Anschnitt
nur spätere Gelegenheiten. Die Werte für RETI schließen die fünf
Takte des Rücksprungs ein.

| Eigene Takte bei verdrängten Öffnungen | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Anschnitt X1 bis Auswahl | 223 | 230 | 232 | 345 | 402 | 404 | 406 |
| Anschnitt X2 bis X350 bis Auswahl | 173 | 230 | 232 | 345 | 402 | 404 | 406 |
| Frischer Eintritt bis Auswahl | 170 | 171 | 172 | 345 | 402 | 404 | 406 |
| Rest bis RETI lang | 215 | 217 | 218 | 219 | 220 | 221 | 222 |
| Rest bis RETI kurz | 107 | 109 | 110 | 111 | 112 | 113 | 114 |

Die drei Graphen enthalten 1.619, 1.581 und 1.506 Knoten nach
Auflösung der Schleifen. Die [Rücksprunggrenzen](wait_activeamort.md)
betragen 14 für die Wurzel sowie zwei, vier und fünf für die
Schiebeoperationen. Sämtliche 350 Schritte werden für drei
Kombinationen aus Austrittsrate, Nachfolgersperre, Z-Zeitbasis und
Beobachtungszustand Kante für Kante gegen die Graphen geprüft.

## Wiederholung

Ab `research/task0032-ports` mit denselben Eingaben wie bei der
[Aktivierung](wait_rxwakesuccess.md).

```sh
python3 -B joint/wait_rxfirstx.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxfirstx_test joint.wait_rxwakesuccess_test
python3 -B joint/wait_rxfirstx.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeilen mit LF

* Vorlauf auf den gebundenen Speicher- und Registerwerten
  `9436d7963cfb1502fc593b802ca6d40cd276ac22c9650c0779cdb024b33d5973`
* Rechnung
  `51b71cd7e4b6ba702f359cd3cda2c26fd3b55abab52ffbf27d29216fc4d4d7fd`

Die [Tests](wait_rxfirstx_test.py) prüfen unter anderem die Grenzen
des Gültigkeitsbereichs und veränderte Eingangsdaten. Dieser
bedingte Zeitnachweis erteilt keine Hardwarefreigabe.
