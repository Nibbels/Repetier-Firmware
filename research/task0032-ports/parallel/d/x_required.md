# Benötigte Arbeit vor der ersten Heiz-CLI

**Bei 16 Byteenden am Reglereintritt und lückenloser Folge reichen
6.529 reine Vordergrundtakte bis zur Heiz-CLI.** Dann bleiben bei
TX im produktiven X-Schritt höchstens zwei Abschlüsse. Bei zehn
Byteenden reichen 4.529, um bereits alle auszuschließen. Diese
Grenzen auf dem [X44-Kontrollpaar](x_pair.md) geben A eine prüfbare
Anforderung an die jeweilige Fahrt. Sie setzen keinen gemessenen
Reglerwert aus einem anderen ELF voraus.

## Anforderung an A und C

Zeitnull ist der Eintritt in den betrachteten Regleraufruf. Bis
zur ersten unterbrochenen Heiz-CLI müssen die eigenen Takte F
nachgewiesen werden. Für den Draht und die B-Auswahlen gelten
die [Bedingungen des alten Schnitts](x_wire.md), insbesondere
erfolgreiche RX-Aufnahme, kein wartendes Byte bei TX, ein
ununterbrochenes COMPB-Raster und vollständig bediente B vor TX.
n umfasst alle nach Zeitnull noch möglichen Abschlüsse im
betrachteten Hostfenster. C muss eine weitere Freigabe über die
anschließende Empfangslücke hinweg gesondert ausschließen.
Z zählt die erste Phase und die Summe zusätzlicher Drahtpausen.
Für jedes k liegt das nächste Ende spätestens bei Z + 640k.

| n | Z höchstens | F für höchstens zwei | F für höchstens eines | F für keines |
|---:|---:|---:|---:|---:|
| 10 | 170 | 2.943 | 3.501 | 4.059 |
| 10 | 640 | 3.413 | 3.971 | 4.529 |
| 16 | 170 | 6.059 | 6.617 | 7.175 |
| 16 | 640 | 6.529 | 7.087 | 7.645 |
| 16 | 809 | 6.698 | 7.256 | 7.814 |
| 17 | 640 | 7.087 | 7.645 | 8.203 |

Für n = 16 und Z ≤ 640 reichen bei reiner Grundbuchung 6.498,
bei Zusatzbuchung 6.422 und bei Vorhalt 6.529 für höchstens zwei.
Eine frühere, bereits abgeschlossene Timer1-Ausführung mit X-Flanke
darf bei getrenntem Nachweis mit mindestens 680 weiteren Takten
in die Mindestarbeit eingehen. Bei n = 17 fehlen gegenüber 6.698
bereits 389. Auch ein Unterschreiten der Grenze belegt keinen Fehler.

## Direkte Umkehr der Drahtrechnung

Zum TX-Zeitpunkt s seien k Enden vollständig bedient. Ohne die
seit Zeitnull fälligen B beträgt die Mindestarbeit D = F + X + 82k.
X ist die [produktive Weguntergrenze](x_pair.md). Je fälligem B
kommen mindestens 232 hinzu. Für s ≥ 1 muss gelten

`s − 232 × ⌊(s−1)/4096⌋ ≥ D`.

Ist der nächste Abschluss noch ausstehend, muss zugleich s < T
mit T = Z + 640k gelten. Bei T = 1 ist das ausgeschlossen.
Für T ≥ 2 wächst die linke Seite auf jeder Rasterstrecke um eins
pro Takt. Die Endwerte vollständiger Strecken steigen um 3.864.
Das größte mögliche Ergebnis vor T liegt daher entweder am Ende
der letzten vollständigen Strecke oder bei T−1. Mit
q = ⌊(T−2)/4096⌋ lautet die benötigte Untergrenze für D

`1 + max(T−1−232q, 4096q−232(q−1))`,

wobei der zweite Term für q = 0 entfällt. Wer nur das letzte s
prüft, übersieht den Sprung an der Rastergrenze. Um höchstens
r Abschlüsse nach TX zuzulassen, subtrahiert der Prüfer X + 82k
und bildet das Maximum über 0 ≤ k < n−r und null.

[Der Prüfer](x_required.py) verlangt die JSON-Zeile aus dem
[Paarlauf](x_pair.md#wiederholung). Die [Tests](x_required_test.py)
zählen vier vollständige Raster und fünf B-Preise nach, vergleichen
mit der Vorwärtsrechnung und prüfen jeweils einen Takt unter
der Grenze.

```sh
python3 -B -m parallel.d.x_required 3005 "$OUT/3005.json"
python3 -B -m unittest parallel.d.x_required_test
```

## Restzahl auf f37aed6b

Die [neue Paarrechnung](x_pair.md#abschluss-auf-f37aed6b)
liefert für die ungünstigste Aktivierung 901, RX-Veröffentlichung
82 und COMPB mindestens 232 Takte. Für erste Phase samt Pausen
bis 640 folgt bei leerer Hardware am TX-Schnitt und allen oben
genannten Voraussetzungen diese Mindestarbeit F des Reglers.

| Mögliche Enden ab Reglereintritt | Für höchstens zwei nach TX | Für höchstens eins | Für kein weiteres |
|---|---:|---:|---:|
| 10 | 3.413 | 3.971 | 4.529 |
| 16 | 6.529 | 7.087 | 7.645 |
| 17 | 7.087 | 7.645 | 8.203 |

Für 16 und höchstens zwei reichen bei nachgewiesener Grundbuchung
6.498, bei ECMP-Zusatzbuchung 6.422. Für Vorhalt gilt 6.529.
Daher wäre F = 6.704 ohne zusätzliche Arbeit ausreichend für 16
und erste Phase samt Pausen bis 815. Für 17 und 640 genügt diese
Untergrenze allein nicht. Der [Nachweis früherer Aufrufe](x_prior.md)
kann die Restzahl weiter einschränken. Die Rechnung umfasst keine
zusätzliche Sendefreigabe hinter dem gezählten Fenster.

```sh
python3 -B -m parallel.d.x_required 3006 "$OUT/3006.json"
```

SHA-256 der sortierten JSON-Zeile mit LF
`511520595c7652de9cd1ca8550b91bde8d129a57f11c85d33d34f9062e214b97`.
