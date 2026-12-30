# X44 · Timer1 bei der ersten ADC-Veröffentlichung nach N15

**Unter den nachstehenden Bedingungen gelten die UDR-Fristen für
Byteenden bis C + 228.826.** Das umfasst in den vier gebundenen
Fahrten alle 198 V2-Bytes bis N23 und zehn weitere von N24.
Bis zum Ende von N19 verwendet diese Aussage zusätzlich die 24
abgeschlossenen Timer1-Aufrufe. Nach diesem Schnitt sind die Lücken
zwischen Byteenden ab 640 Takten frei. Erst zum Schluss ordnet der
[Prüfer](wait_rxcredit.py) die beobachteten Paketzeiten dem Ergebnis zu.

Arduino #2995, C bei 120.474.342. Es gelten die [Hostübergabe](wait_rxhandoff.md),
der [Leerlauf vor C](wait_rxmove.md#leerlauf-vor-c) und die Bedingungen
für die [ersten fünf Pakete](wait_rxnext.md) bis C + 230.105. Dazu
gehören korrekte Register und Speicherobjekte, keine andere Bewegung
oder Stornierung, ruhende Tasten, leere E-Salden, Nullversatz und
ausgeglichene Z-Korrektur. Die detaillierte Untergrenze der
Planerlaufzeit wird hier nicht gebraucht.

## Was bis Ende N19 feststeht

Der Zähler für das erneute Anlegen der vier Warteeinträge ist vor C
abgelaufen. Der vorherige Timer1 hat ohne Rest TOP 3.000 gesetzt.
Die unabhängige [Empfangsrechnung](wait_rxgap.md) deckt bereits
den Schnitt bei +80.400 ab, auch wenn zu diesem Zeitpunkt noch ein
RX aussteht.

* In den gebundenen Aufrufen liegen die Flags bei +2.127 bis +71.150
  im Abstand 3.001. Alle 24 Aufrufe sind weniger als 1.840 Takte
  nach ihrem Flag abgeschlossen. Der vorherige TOP gilt daher bis
  zum provisorischen TOP 61.000. Die [Anhebung](wait_rxarm.md) um
  128 oder 160 greift hier weder bei 3.000 noch bei 2.000 noch bei
  32.768. Ein erneutes Flag während des Aufrufs ist ausgeschlossen.
  Ohne Rest beginnt der nächste Aufruf wieder im regulären Pfad.
  Bei den ersten 23 Entscheidungen verlangt der Folgeabstand jeweils
  Leerlauf. Ein erneuter Versuch hätte Abstand 2.001 und die
  Entnahme Abstand 32.769.
* Das letzte Flag bei **+71.150** wird sofort bedient. Der Aufruf
  endet bei **+71.976**. Bei Leerlauf oder erneutem Versuch müsste
  bis +74.151 das nächste Flag vorliegen. Bis zur Auswahl reichen
  355 für einen laufenden Dienst sowie 284 + 6 für den Vordergrund.
  Mit [5.178 bis RETI](wait_rxlate.md) wäre der Aufruf spätestens
  bei **+79.974** vollständig in den Daten. Bis +80.400 fehlt er.
  Unter diesen Voraussetzungen war der 24. Aufruf die Entnahme.
* Die erste Teilperiode umfasst 32.769 Takte. Das nächste Flag folgt
  bei +103.919. Die verbleibenden 67.232 Takte können frühestens ab
  diesem Flag verstreichen. Damit kann der zweite Warteeintrag
  erst ab +171.151 ausscheiden. Bis +230.105 bleiben dann 58.954
  Takte. Bei [mindestens 34.465 Takten](wait_rxascii.md) je weiterem
  Abstand reicht das höchstens für die dritte Entnahme. Die nominale
  Bewegung beginnt in diesem Fenster noch nicht.

## Der Rückstand über B26912

Der Temperaturzähler erreicht höchstens 357 von 391. Von 56 COMPB
und 15 Überläufen gibt es nur eine ADC-Veröffentlichung und keinen
Heizungsrahmen. Die Rechnung endet direkt vor B26944. Der
[Ausgleich bei B26937](wait_rxcomp.md) benötigt höchstens 354 Takte
und liegt 4.160 Takte nach dem letzten Überlauf. Für die normalen
Timer0-Dienste gilt die [Rechnung mit Sendepausen](wait_rxgap.md).
Der längere Rückblick beträgt jetzt 1.457 Takte. Zusammen mit 1.919
abzüglich 33 zur Auswahl bleiben es weniger als 4.032. Somit ist
weiterhin höchstens ein Paar aus Überlauf und COMPB relevant.

Bei [B26912](wait_rxlate.md) dauert COMPB höchstens 495 Takte und
kehrt spätestens 1.376 Takte nach seinem Flag zurück. Ist B26912
für eine Folge relevant, kann deren erstes Byte frühestens bei
99.034 − (1.919 − 33) = **97.148** enden. Der letzte betrachtete
Zeitpunkt liegt spätestens bei 99.034 + 1.376 + 1.919 = **102.329**.
Das ganze Fenster liegt zwischen der Rückkehr des ersten Warteeintrags
und dem nächsten Timer1-Flag. Es genügen der UART-Rest von 74,
der Vordergrund, beide Timer0-Dienste, die früheren RX und 33 Takte
bis UDR0.

| Lesung in derselben Folge | Bei B26912 ab erstem Ende | Sonst ab erstem Ende | Prüfgrenze |
|---|---:|---:|---:|
| Erste | 998 | 1.276 | 1.279 |
| Zweite | 1.081 | 1.625 | 1.919 |
| Dritte | 1.167 | 1.709 | 1.919 |

Die dritte Lesung erfolgt vor dem frühesten vierten Byteende. Die
Rechnung verwendet keine späteren beobachteten Lesungen. Das zehnte
Byte von N24 endet in den vier Fahrten bei +228.680, das elfte bei
+229.320. Bei anderer Kreditzeit verschiebt sich die Paketgrenze.
Ein anderer Timer1-Vorlauf bis +80.400 und der spätere aktive
X-Schritt bleiben offen. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxcredit_test
python3 -B joint/wait_rxcredit.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$W/joined8" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`b15de45ffd4a31719af728e9b5a9656fb7d942d3b25b5e26a467f08aea4da843`.
