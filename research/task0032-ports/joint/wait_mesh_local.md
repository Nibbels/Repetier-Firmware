# X44 · Lokale Z-Korrektur über ein schiefes Bett

Auch bei **810 Schritten Höhenunterschied im Gesamtprofil** lässt sich
das Z-Warten vor der Queue abschnittsweise ausschließen. Der
[Prüfer](wait_mesh_local.py) verwendet die tatsächlich betrachteten
XY-Bereiche und die Z-Ausblendung. Er errechnet zusätzlich, wie viele
erfolgreiche Korrekturschritte je Abschnitt für diesen Nachweis genügen.
Die folgenden Ergebnisse stammen aus einem synthetischen 3×3-Profil.

| Fall | Erforderlicher Fortschritt je Abschnitt oder früherer Gleichstand | Obergrenze des Rückstands |
|---|---:|---:|
| Erste 16 × 16 mm, SenseOffset 0 bis 180 µm | 0 | 294 |
| Diagonale über das ganze Gitter und zurück, beliebig oft, SenseOffset 0 bis 25 µm | 27 | 314 |
| Dieselbe Folge bei beobachtetem Gleichstand in jedem Abschnitt | Gleichstand | 138 |
| 40 Änderungen um je 13 Schritte an der Vorderkante, einmal | 6 | 286 |

Alle Werte sind Z-Schritte. Die Wartegrenze beträgt einschließlich
320. Die Beispiele setzen durchgehend aktiven Ausgleich bei 1.280
Z-Schritten/mm und die Bedingungen der [Mesh-Rechnung](wait_mesh.md)
voraus. In den Beispielen sind Referenz und manueller Offset null.
Die Methode lässt beliebige feste gültige Werte zu.

## Welche Daten in den Prüfer eingehen

* `Profile` erhält die bereits zugelassenen, kalibrierten X- und
  Y-Stützstellen in Schritten und die nichtnegativen Tiefen, je
  Y-Zeile in aufsteigender X-Reihenfolge. Die Zulassung des Profils
  durch das Gerät bleibt Voraussetzung. Der Prüfer liest kein EEPROM.
* `targets` erhält inklusive Intervalle für X, Y, Z, Ausblendstart
  `fade` und SenseOffset `live`. Ohne genauere Angabe verwendet es
  alle Starts von 1 bis 1.280 Schritten und alle Werte von 0 bis
  300 µm. Maßgeblich sind die zur Berechnung gelesenen nominalen
  Koordinaten in `BedMesh.cpp` 58–91. Sie können beim Veröffentlichen
  schon überholt sein. Geplante Endpunkte allein genügen daher nicht.
* `path` startet unmittelbar bei der ersten Veröffentlichung mit dem
  angegebenen Intervall des angewendeten Stands. Jedes Ziel bis zum
  Ende der Folge muss einem der aufeinanderfolgenden Abschnitte
  zugeordnet sein. Pro Abschnitt gilt mindestens eine Veröffentlichung.
  Beliebig viele weitere sind zulässig, solange ihr jeweiliges Ziel
  im selben Intervall bleibt. Ein bereits vorher aktives Ziel ist
  einzubeziehen, wenn es im geprüften Zeitraum weiter gilt.
* `progress` gilt ab der ersten Veröffentlichung des Abschnitts bis
  unmittelbar vor der ersten des nächsten Abschnitts. Beim letzten
  Abschnitt gilt es bis zum Ende der Folge. Es darf ein gemeinsamer
  Wert oder je Abschnitt ein eigener Wert angegeben werden. Es zählen
  nur belegte Änderungen des angewendeten Stands um eins zum jeweils
  gültigen Ziel, auch das Verrechnen eines entgegengesetzten Schritts.
  Wahlweise genügt ein früherer beobachteter Gleichstand mit einem
  gültigen Ziel desselben Abschnitts. `SETTLED` verlangt diesen
  Gleichstand ausdrücklich. Ohne Nachweis gilt null. Zeitablauf,
  Timeraufrufe und gesperrte Schrittversuche geben keinen Fortschritt.

Beispiel für die Verwendung im Verzeichnis `research/task0032-ports`.

```python
from joint.wait_mesh_local import Profile, targets, path, minimum

axis = (0, 12000, 24000)
profile = Profile(axis, axis, ((0, 260, 520), (60, 340, 630), (150, 430, 810)))
patch = targets(profile, (0, 2400), (0, 2400), (200, 500), (300, 360), (0, 180))
assert patch == (-64, 230)
assert path((patch,), (0, 0), repeat=True)['margin'] == 26
assert minimum((patch,), (0, 0), repeat=True) == 0
```

## Lokale Interpolation und Ausblendung

Der Prüfer schneidet jede XY-Fläche an allen enthaltenen Gitterlinien.
Er verbindet zwei unabhängige Schranken.

1. Innerhalb einer Zeile ist die ganzzahlige Interpolation auf jedem
   Teilstück monoton. Extrema liegen an den Grenzen oder Stützstellen.
   Bei festem Anteil t in [0, 1] ist
   `a + trunc((b − a) × t)` in beiden ganzzahligen Stützstellen
   monoton. Steigt a um eins, sinkt der abgeschnittene Anteil um
   höchstens eins. Für b ist die Monotonie unmittelbar. Damit darf
   die Y-Rechnung zeilenweise die kleinsten und größten möglichen
   X-Ergebnisse einsetzen.
2. Bei gegenläufigen Nachbarzeilen können diese Extreme an
   unterschiedlichen X-Positionen liegen. Die bilineare Rechnung
   ohne Abschneiden nimmt ihre Extremwerte in den Ecken jedes
   Teilrechtecks an. Der Prüfer bestimmt sie als exakte Brüche.
   Die Fehler der beiden X-Werte sind jeweils kleiner als eins.
   Ihre gewichtete Mischung bleibt unter eins, beim Abschneiden in
   Y kommt weniger als eins hinzu. Für die reellen Extrema m und M
   liegt der ganzzahlige Wert damit zwischen `floor(m) − 1` und
   `ceil(M) + 1`. Bei diametralen Tiefen 0 und 810 in einer Zelle
   schrumpft das Intervall auf der horizontalen Mittellinie so von
   [−810, 0] auf [−406, −404].

Für positives Z wächst die Korrektur monoton mit der lokalen Höhe und
mit Z. Ein späterer Ausblendstart kann sie nur verkleinern. Die
Endpunkte der Intervalle genügen daher auch über die Übergänge der
Ausblendung hinweg. Null und negatives Z werden mit dem Zuschlag von
13 Schritten gesondert behandelt. Der kombinierte gerundete Offset
wird anschließend addiert.

## Fortschritt und Wiederholung

Ist der Stand beim Eintritt in [a, b] und jedes Ziel in [L, H], dann
beträgt der größte mögliche Rückstand höchstens
`max(H − L, H − a, b − L)`. Außerhalb des Zielintervalls können alle
erfolgreichen Schritte nur hineinführen. Einmal darin, bleibt der Stand
dort auch bei weiteren Veröffentlichungen desselben Abschnitts. Bei p
belegten Schritten oder vorherigem Gleichstand ergibt sich deshalb für
den nächsten Eintritt das Intervall

`[min(L, a + p), max(H, b − p)]`.

Ein belegter Gleichstand allein erlaubt sofort [L, H]. Für eine ganze
Folge ist die untere Grenze damit entweder konstant oder von der Form
`min(c, a + P)` mit P ≥ 0. Für die obere gilt entsprechend ein Maximum.
Das kleinste Intervall, das Anfang und Ende zusammen enthält, wird daher
bei erneuter Anwendung in sich abgebildet. `repeat=True` prüft die
Folge ein zweites Mal mit diesem erweiterten Start. Damit sind beliebig
viele Wiederholungen unter denselben Bedingungen abgedeckt. Höhere
Fortschrittswerte können die Schranke nur verbessern. `minimum` sucht
die kleinste hinreichende einheitliche Zahl zwischen 0 und 320 binär.
Bei einem erfolgreichen Nachweis genügen 320 bereits zum Eintritt ins
Zielintervall. `None` bedeutet, dass selbst ein Gleichstand pro Abschnitt
für diesen Nachweis nicht ausreicht.

Im Beispiel mit 150 XY-Schritten/mm durchläuft die Diagonale 20
Teilflächen von je 8 × 8 mm und dieselben Flächen rückwärts.
Z steigt von 200 bis 1.200, der Ausblendstart liegt bei 260 bis 320.
Bei 27 Schritten je Abschnitt ergibt sich [−255, 32] als wiederholbarer
Anfangsbereich, bei 26 überschreitet die Rechnung mit 332 die Schwelle.
Die tatsächliche Bewegung muss den verwendeten Fortschritt belegen.

**Kleine Zieländerungen allein genügen nicht.** An der Vorderkante
sinkt das Ziel bei 40 Veröffentlichungen um je 13 Schritte. Nach je
fünf erfolgreichen Schritten in den ersten 39 Abschnitten steht die
Korrektur bei −195. Mit dem letzten Ziel −520 bleiben 325 Schritte
offen. Bei freiem Weg und den übrigen Voraussetzungen der
[Warteentscheidung](wait_mesh.md) wäre damit ein Warten möglich.
Bei bloßer Überschreitung einer konservativen Obergrenze bleibt die
Entscheidung offen.

## Wiederholung der Prüfung

```sh
python3 -B joint/wait_mesh_local.py "$W/source"
python3 -B -m unittest joint.wait_mesh_local_test
```

Die [Tests](wait_mesh_local_test.py) prüfen die Interpolation unabhängig
mit Brüchen, kleine Zustandsräume durch vollständiges Aufzählen und
200 reproduzierbare Folgen gegen jeweils zehn Durchläufe. Die Prüfung
bindet die Quellen von Arduino #2995. Sie belegt keine tatsächliche
Messreihe, UART-Zeit oder allgemeine Freigabe.
`conditional=True`, `releaseProof=False`.
