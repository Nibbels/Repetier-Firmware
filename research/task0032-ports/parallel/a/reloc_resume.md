# X44, Wiederanlauf ab N238 auf #3006 und #1442

**Die vier V2-Spuren enthalten 129 ununterbrochene Sendefolgen
ab N238.** Die [frühere Rechnung](../../joint/wait_rxforkcheck.md)
für #2995 hatte 128. Bei 500 ms beginnt N244 nach 6.377 Takten
Sendelücke eine neue Folge. In den anderen drei Fahrten bleiben die
Paketgruppen gleich. Die alten zeitlichen Schranken hängen zusätzlich
vom Programm, den Timerphasen, den E-Zuständen und dem Vordergrund ab.

## Empfang und Bewegung

[Auswertung](reloc_resume.py) der [vier Fahrten](reloc_short.md).
C ist der Aufruf von N15 bei 120.510.361, T das erste Byteende N238,
jeweils in CPU-Takten. X zählt die steigenden Flanken ab N15
einschließlich der ersten 1.402 in Gegenrichtung.

| Pause | T − C | Erste Folge | Folgen bis N273 | X im Empfang N238–254 | Höchstes Lesealter 1 / 2 bis N254 |
|---:|---:|---|---:|---|---:|
| 0 ms | 23.134.785 | N238 | 36 | 6796–7287 | 691 / 774 |
| 200 ms | 26.334.785 | N238–243 | 31 | 7739–8046 | 815 / 899 |
| 275 ms | 27.534.785 | N238–243 | 31 | 8092–8192 | 528 / entfällt |
| 500 ms | 31.134.785 | N238–243 | 31 | 8169–8170 | 636 / 719 |

Bis N273 gehören weiterhin je 760 Byte zu diesen Folgen. Das
Byte-Raster beträgt 640 Takte. Das Lesealter zählt **ab dem ersten
Byteende derselben Wartezeit**. Ein bei RX-RETI schon vorliegendes
Byte setzt die Uhr fort, auch über Paketgrenzen. Bis N273 betragen
die beobachteten Maxima über alle vier Fahrten 835 / 919. Keine
dritte Lesung. Bei 0 und 200 ms liegt die Ausführung der Grenze
N237/238 hinter dem Empfang N254. Im betrachteten Empfangsfenster
folgen auf 57 bzw. 35 positive E-Pulse jeweils leere Abschaltdienste.
N237 hinterlässt später 32 bzw. 15 belegte Plätze, Austritt 3.703
und Eintritt 3.704 Schritte/s. Es gibt keinen Neustart aus leerer Queue.

## 275 ms

Gegenüber dem [früheren T](../../joint/wait_rxforkphase.md) relativ
zu C liegt das erste Byteende 12.852 Takte früher. Das liegt außerhalb
der alten Verschiebungen von −320 bis +319. Auch nach Neusetzen
des Nullpunkts auf das jeweilige T scheitert die Übertragung.

| Ereignis | Aktuell ab T | Alte Bedingung ab T bei Δ = 0 |
|---|---:|---:|
| Rückkehr Abschaltung nach X8093 | 8.119 | vor 26.055 |
| Flag X8103 | 42.111 | ab 59.495 |
| RETI X8106 | 55.999 | bis 75.260 |
| Flag X8108 | 63.713 | 81.498–83.463 |

X8108 fällt bereits in N242 und unterschreitet auch die alte
Untergrenze von 81.261 relativ zum verschobenen Byteende. B33626
ist schon bei +29.226 zurück, vor Auswahl X8100 bei +30.891.
Der Haltedienst nach X8100 endet bei +34.382. Es folgen
Richtungswechsel, Rückpuls und Abschaltung. Beim späteren Halt
nach X8168 bleiben sechs Queueplätze belegt. Zwischen X8168 und
X8169 liegen 49.281 Takte.

## 500 ms

Die Queue läuft nach N237 leer. Die erste reguläre Linie N238
wird bei T + 71.480 veröffentlicht. Das erste Timer1-Flag zur
Entnahme eines Warmups kommt 87 Takte danach. W = C + 31.206.352
liegt im [alten Bereich](../../joint/wait_rxfork253.md).
Vier Entnahmeflags im Abstand von 100.001 Takten führen zur
Aktivierung A = W + 400.004. Nun folgt B34613 bei A + 19.
N253 beginnt mit einem Byteende bei A + 18.104. Das passt zum
alten Bereich relativ zu A, liegt aber bei C + 31.624.460 vor
dem gemeinsamen Fenster für alle W. Nach seinem Ende samt
1.919 Takten Nachlauf bleiben 13.876 bis zum ersten X-Flag.

Die beiden letzten Rückpulse nach X8168 und die anschließende
Abschaltung hinterlassen E netto 780. Diese Zahl stimmt mit den
Ringdaten samt Wiederholungen überein. Bis zum Wiederanlauf gibt
es keinen weiteren COMPA-Dienst. X8169 steigt bei C + 31.654.404.
Die ersten drei X-Schritte der Linie mit 4 E- auf 31 X-Schritte
ergeben aus Phase null die Phasen 27, 23, 19. Nur der erste bucht
einen Grundschritt. Aus den gespeicherten Rampendaten folgen bei
Faktor 147 und Energiezuwachs 457.140 die Vorhalte 1, 2, 2.
Der erste Saldo +2 erlaubt die Wahl der positiven Richtung.
Zwei Pulse und der leere Dienst sind bei T + 528.247 abgeschlossen.

**N254 beginnt vor X8170.** Sein erstes Byte endet bei T + 534.882
mit E netto 782 und Vorhalt 1. Der zusätzliche Vorhalt auf X8170
führt zum dritten Puls. COMPA schaltet bei T + 543.223 wieder ab
(angegeben ist die Rückkehr). N254 endet bei T + 548.322.
Das Flag X8171 folgt bei T + 555.002. Der
[alte Eingang](../../joint/wait_rxforkidleup.md) vor X8171 mit
Vorhalt 2 und noch vorgemerktem Abschaltdienst passt damit nicht.

## Prüfgrenze

Die Spuren enthalten IRQ-Zeiten, Pinänderungen und Ringbilder.
Vorhalt und Abschalten werden daraus unter den regulären
Betriebsbedingungen abgeleitet. Sie sind keine direkt aufgezeichneten
SRAM- oder TIMSK-Schreibwerte. Der Prüfer bindet die 562 Byte von
Vektor 21 in beiden Programmen und prüft die Pinänderungen samt PC.
Bei I = 36 und DIR-Wartewert 40 ist das Restwort nach der Planung des
nächsten Vergleichs null. Der Prüfer verlangt das passende nächste
Flag, bevor er den leeren bzw. gehaltenen Abschaltpfad mit 145 bzw.
168 Takten zuordnet. Beide führen zur Maskierung bei `0x2b370`.
Es gelten aktives Advance, intakte Freigabe und unveränderte
E-Konfiguration. Andere Zeitlagen und die früheren Rangrechnungen
sind daraus nicht bewiesen. Keine neue Aufnahme oder Hardwareprüfung.

Die vier Ordner enthalten jeweils `0.json` und `200.json` bzw.
`275.json` und `500.json`. Es gelten die vorab geprüften
Zuordnungen der Pilotspuren zu Arduino und die frischen
[Native-Spuren](reloc_v2_bind.md). Der Prüfer verlangt alle acht
Dateien und beide Originalarchive als zusammengehöriges Paar.
Für die Wiederholung sind auch #3007 und #1443 mit denselben
Programmen gebunden.

```sh
python3 -B reloc_resume.py "$SHORT" "$V2" "$SHORT_NATIVE" "$V2_NATIVE" "$ARDUINO" "$NATIVE"
```

Im ersten Bericht überschrieben bei 500 ms die Zeitpunkte N254
die gleichnamige Übersicht der RX-Paare. Das Zeitfenster heißt
jetzt `N254window`. Die [anschließende Fristrechnung](reloc_resume_bound.md)
holt die Zählungen direkt aus der Spur.

SHA-256 der Ergebniszeile mit LF
`c0fb67cb6a5844075b7cd0930e0609fcd67b047240bfbc066da018e95f72bb06`.
