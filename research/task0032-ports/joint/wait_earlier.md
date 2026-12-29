# X44 · Regelmäßige Z-Warteaufrufe vor den drei Einstiegen

**Auch zusätzliche pulsfreie Warteaufrufe führen unter den folgenden
Bedingungen zu keinem der drei Einstiege.** Die Rechnung setzt keine
feste Zahl solcher Aufrufe voraus. Sie ergänzt den [direkten
X-Abschluss](wait_close.md). Es geht um die [drei Zeitfälle](wait_settle.md)
für eine bestimmte E-Pulsfolge am selben Adresspaar.

| Dienste nach X-Freigabe bis Einstieg | Vorgelagerte Warteaufrufe | Frühestens nötig | Spätestens möglich | Reserve |
|---|---:|---:|---:|---:|
| Richtung bis Vergleich 15 | mindestens einer | −8.329 | −8.417 | 88 |
| Richtung bis Vergleich 16 | mindestens einer | −5.321 | −5.416 | 95 |
| Richtung und Puls bis 16 | einer, Zeit zwischen Richtung und erstem Treffer | 1.086 | 1.049 | 37 |
| Richtung und Puls bis 16 | mindestens zwei, Zeitpunkt des Pulses | −5.113 | −5.186 | 73 |

Null ist der Eintritt in die Heizfunktion. Die ersten beiden Zeilen
betreffen drei offene Rückschritte bei 15 sowie zwei oder drei bei 16.
Nur für zwei bei 16 ist vorab auch ein Rückpuls möglich.

## Geltungsbereich

Es gelten die [Bedingungen am Ende von X](wait_return.md), für die
[alte E-Uhr](wait_settle.md) und ab dem jeweiligen Einstieg weiterhin
alle [Bedingungen der kurzen Folge](wait_span.md). Insbesondere liegt
der Zielpuls im Fenster −1.785 bis −1.720 bei festem E-Intervall 36.
Keine Buchung, kein Abbruch und keine erneute Freigabe. Die Wahl der
Richtung heißt D, der erste Rückpuls nach D heißt P.

Zwischen beiden Abschnitten liegen hier ausschließlich reguläre
Warteaufrufe der belegten Queue ohne Z-Flanke, mit nichtnegativer
Z-Zeitbasis nach Gutschrift. Die negative Korrektur ist beweglich und
größer als 320 Schritte. Es gelten die [Wartepfade](wait_clamp.md)
für Neustart oder negative Folgestufe und beide Fristentscheidungen.
Jeder Aufruf verlangt 3.000. Die [CTC-Zeitbasis](wait_cadence.md)
ist intakt. Kein offener Sollrest am nächsten regulären Eintritt,
kein verdeckter Vergleich, keine übersprungene Gutschrift und hier
auch kein reiner Zwischenaufruf zum Abtragen einer Restzeit.
Ein kleinerer programmierter TOP würde einen Rest hinterlassen.
Zwischen zwei regulären Treffern liegen also mindestens 3.001 Takte.
Eine Verlängerung durch die letzte Zählerprobe ist zunächst erlaubt.

Für die früheren Dienste gelten die [warmen Zeitgrenzen](wait_counts.md)
mit höchstens 231 für A, 423 für B, 111 für den Überlauf, 82 für RX
und hier bis 84 für TX. A ist der autonome Extruderdienst. B und
Überlauf folgen ihren eigenen Rastern. Keine weitere Quelle. Die
Preise sind Voraussetzungen für die Übertragung von Arduino #2995.
Im Vordergrund gelten die [neun geprüften Heizwege](wait_span.md)
und sonst höchstens 163 Takte bis zur nächsten Auswahl. Die längste
Lücke kostet 381 und endet spätestens 6.220 eigene Takte vor null.

## D ohne vorausgehenden Rückpuls

f ist der erste Timer1-Treffer nach dem X-Abschluss. Bei der Rückkehr
aus dem X-Aufruf ist das [frische Flag](wait_return.md) schon fällig,
falls D noch nicht gewählt wurde. Es kann kein niedrigerer Dienst
vor D beginnen. Selbst wenn Timer1 bei f gewinnt, kommt D spätestens
an der ersten Öffnung, also bis **f + 381 + 165**.
Mit mindestens einer Periode bis zum Einstieg bei −5.962 oder −2.961
ergeben sich die ersten beiden Tabellenzeilen.

## D und P mit genau einem vorherigen Warteaufruf

Ein B, das bei f noch läuft oder wartet, kann nicht bereits vor den
beiden letzten Öffnungen des X-Aufrufs fällig gewesen sein.
Andernfalls hätte es eine der beiden gewonnen. Bei 31 und 36
eigenen Takten kann nur einmal A vorziehen. Für den Überlauf reichen
die letzten vier Stellen bei 28, 29, 31 und 36. Vor der vierten
liegen höchstens 8 + 3 × 423 Takte. Das erlaubt höchstens ein A und
zwei B, selbst mit einem alten B. Ein im X-Timer gewählter Dienst
endet vor f. Das Flag eines noch offenen oder angeschnittenen
Dienstes hat bei f daher höchstens folgendes Alter, einschließlich
eines Takts für Gleichzeitigkeit.

| Dienst | Rechnung | Höchstalter |
|---|---|---:|
| B | 1 + max(1.001, 2 × 423 + 207 + 163) | 1.217 |
| Überlauf | 1 + max(1.001, 4 × 423 + 207 + 163) | 2.063 |

Selbst mit altem B reichen 423 + 381 + 163 + 4 < 1.000 zum
Einrichten des vorläufigen TOP. Bis **vor** einer ersten Wiederholung
von A, B oder Überlauf sind ein Anschnitt und zehn weitere Plätze
zu bezahlen. Die letzte Öffnung liegt spätestens bei
437 + 381 + 231 + 423 + 111 + 8 × 84 = **2.255**.
Seit Ende eines angeschnittenen A vergehen damit weniger als
[2.321 Takte](../advance/spacing.md). Auch mit altem Flag liegen
1.217 + 2.255 unter 4.096 und 2.063 + 2.255 unter 16.384.
Keiner der drei Dienste kann sich im Fenster wiederholen.

Mit dem elften Platz bleiben damit bis zu 1.902 Takte Verzögerung.
Die [letzte Zählerprobe](wait_clamp.md) erreicht einschließlich
vier Takten Reserve höchstens **943 + 1.902 + 4 = 2.849**. Die
Anhebung um 128 bleibt unter 3.000. Die Zeit von f bis zum
Einstieg 16 beträgt also genau 3.001 Takte. Damit ist f = −5.962.
D lag spätestens bei −7.048 und P frühestens bei −5.113.
Für D bis f gilt die [bereits geprüfte Schranke](wait_close.md)
von 1.049. Erst an dieser Stelle wird die absolute PWM-Phase benötigt.

## D und P mit mindestens zwei vorherigen Warteaufrufen

t sei der zweite Wartevergleich nach dem X-Ende. Dann gilt
f ≤ t − 3.001 und t ≤ −5.962. Aus D ≤ f + 546 folgt die
Fälligkeit des P-Flags spätestens bei
t − 3.001 + 546 + 136 + 1 + 42 × 64 = **t + 370**.
D ist dann längst beendet. Eine A-Auswahl ist noch bis mindestens
t + 430 möglich. Falls P bereits früher lief, ist die gesuchte
späte Auswahl ohnehin ausgeschlossen.

Für die absolute Grenze muss auch die Lage der langen
Vordergrundlücke stimmen. Endet sie mit der Auswahl von Timer1
bei f, folgen noch f, t und Vergleich 16 mit je mindestens
1.038 eigenen Takten. Diese Auswahl läge spätestens bei
−6.220 − 3 × 1.038 = −9.334. Bei kurzer Lücke genügt f + 163.
Damit liegt D spätestens bei −8.635, das P-Flag spätestens
bei −5.810, mit Rundung auf das 64er-Raster bei −5.824.

* Ist das Flag bei der ersten Öffnung von t bereits fällig,
  gewinnt P spätestens bei max(t + 423 + 163, −6.220) + 165,
  also spätestens bei −5.211.
* Sonst reicht ab Fälligkeit noch ein voller Dienst, die größte
  Lücke von 200 eigenen Takten und ein Takt für Gleichzeitigkeit.
  Die zusätzlichen drei Takte bei gleicher negativer Z-Richtung
  sind enthalten. Das ergibt **−5.810 + 423 + 200 + 1 = −5.186**,
  mit dem 64er-Raster −5.200.

Diese zweite Rechnung braucht keine bestimmte Lage der PWM-Flags.
Frühere f und t können die Grenzen nur vorverlegen.

## Wiederholung

Der [Prüfer](wait_earlier.py) vergleicht die neun Reglerwege und
1.152 Aufrufe je Programm an 3.503 abgerufenen Befehlsadressen.
Zusätzliche Zählerzeit wird am Eintritt und vor den letzten fünf
Öffnungen eingespeist. Das prüft die Fristentscheidungen getrennt
von der Rechnung über zulässige Dienste. Die [Tests](wait_earlier_test.py)
zählen Platzbelegungen und Zeitgrenzen unabhängig nach.

Mit aktiven Assertions und den [Eingaben](../solo_auto.md#wiederholen)
ab research/task0032-ports ausführen.

```sh
python3 -B -m unittest joint.wait_earlier_test
python3 -B joint/wait_earlier.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`085a329398a0014b9147be3f20db5ddecada2c695de078e154eaf63acd02c4bb`.
Die [vorbereitete Empfangsfolge](wait_prior.md) bleibt eine
eigene Gegenprobe. Andere Timer1-Aufträge und andere Pulsphasen
erfordern gesonderte Nachweise.

`conditional=True`, `regularWaits=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
