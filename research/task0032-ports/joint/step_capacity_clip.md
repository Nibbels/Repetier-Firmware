# X44 · Zulassung bei höherer E-Dichte mit Advance

**Drei Primärschritte je E-Grundbuchung reichen bei nominellen
XYZ-Bewegungen mit Achsenstelle und bis zu 419.431 ECMP-Einheiten.**
Dabei dürfen Z und E gleichzeitig fällig sein. Ohne garantierte
Achsenstelle reichen vier Schritte. Die Prüfung umfasst auch
Vorzeichenwechsel und wechselnde Verhältnisse. Dieselben Aussagen
setzen für jede produktive Linie die [Betriebsbedingungen mit
Advance](step_capacity_flow.md) für Arduino #2995 einschließlich
I = 36 voraus. Ohne Advance gilt die [separate Rechnung](step_capacity_plain.md).

| Bedingung pro produktivem Slot | Schritte je E mindestens bei 419.431 | ECMP höchstens bei diesem Abstand | Schritte je E mindestens bei vollem Verhältnis |
|---|---:|---:|---:|
| X als einzige nominelle Raumachse | 3 | 1.684.808 | 5 |
| Achsenstelle | 3 | 811.800 | 6 |
| Nur Dekrement | 4 | 2.602.916 | 7 |

Die ECMP-Einheit ist 2⁻²³. Die mittlere Zahl gilt für beliebige
Linienlängen mit dem links angegebenen Mindestverhältnis. Für die
erste und letzte Abstandsspalte sind die Grenzen für q = offen minus
Vorhalt jeweils −L − 11 bis 11 bzw. −L − 12 bis 12. Der Vorhalt liegt
zwischen null und L ≤ 16.383. Damit scheidet die [Rückgabe wegen
fehlender E-Kapazität](step_capacity.md) aus. Andere Rückgaben und
UART-Fristen bleiben getrennte Fragen.

## Arbeit zwischen Pflichtöffnungen

Der [Prüfer](step_capacity_clip.py) zählt nur Befehle produktiver
Timer1-Aufrufe auf E-Linien. Zwischen zwei Pflichtöffnungen zählt er
höchstens 216 Takte. Das ist eine frei gewählte Grenze für den
angerechneten Anteil der Arbeit. Der reale Abstand darf länger sein.
Der erste NOP bei `0xe7a4` wird nach mindestens 118 eigenen Takten
erreicht. Wir zählen genau diese 118. Nach der letzten Öffnung zählen
höchstens 98 Takte einschließlich RETI. Zusammen bleiben damit auch
über einen Aufrufwechsel höchstens 216 Takte bis zur nächsten
Öffnung. Andere Aufrufe, der Vordergrund, der Hardwareeintritt und
fremde Interrupts zählen null. Die angerechnete Arbeit kann in jedem
Zeitraum höchstens so schnell wie die echte Zeit zunehmen.

Ab jeder Pflichtöffnung kann der kürzeste Weg im Graphen die
Befehle einzeln bezahlen oder in eine zweite Kopie des gesperrten
Abschnitts wechseln. Dort kostet der Weg bis zur nächsten Öffnung
pauschal 216, bei Rückkehr aus dem Interrupt 98. Jeder reale Abschnitt
hat beide Abrechnungen zur Auswahl. Sind zwei Öffnungen direkt
benachbart, ist der einzelne Befehl immer günstiger. Bei der Suche
über eine markierte Stelle bleiben Eintritt und Austritt in derselben
Kopie. So erhält man das Minimum auch dann, wenn die Stelle im
Inneren eines längeren gesperrten Abschnitts liegt.

| Pfad | Innerer Slot H | Davon mit E-Buchung mindestens | Auch am Linienende | Dort mit E-Buchung mindestens |
|---|---:|---:|---:|---:|
| X | 1.045 | 1.091 | 991 | 1.037 |
| Achsenstelle | 970 | 970 | 916 | 916 |
| Nur Dekrement | 855 | 901 | 801 | 847 |

Die X-Zeile verwendet den [X-Pfad ohne nominelles Y oder Z](../solo_e_density.md).
Bei einer Achsenstelle wird wie [zuvor](step_capacity_flow.md) eine
X-, Y- oder Z-Flanke oder die primäre Z-Probe erreicht. Für X und
das bloße Dekrement bringt das Speichern bei `0x2d450` mindestens
c = 46 zusätzliche Takte. Bei der Achsenstelle setzen wir c = 0.
Eine vollständige Linie mit N Primärschritten und e absoluten
Grundbuchungen liefert damit W = NH + ec − 54. Von Linien ohne E
fordern wir keine Arbeit.

## Warum der Folgedienst höchstens 2.604 Takte dieser Arbeit benötigt

Wir betrachten x = q oder x = −q − L, jeweils von der ersten Buchung
an, die x von höchstens eins auf mindestens zwei hebt, solange die
Schwelle bestehen bleibt. In dieser Zeit sind mindestens zwei
Schritte der betreffenden Richtung offen. Für den ersten Puls genügt
die [bisherige Zeitgrenze](../solo_booking.md) F = 19.585. Bei jedem
Puls setzt COMPA den Vergleich auf Zähler plus 37. Bis zum folgenden
Flag reichen 38 × 64 Takte plus vier Takte Unsicherheit. Ab der
Zählerprobe laufen in COMPA noch 48 Takte bis einschließlich RETI.
In ihnen kann keine Arbeit aus Timer1 anfallen. Ein fälliger A gewinnt
spätestens an der nächsten Pflichtöffnung im selbstgesperrten Timer1.
Damit genügen bis zur nächsten Bedienung höchstens
B = 38 × 64 + 4 − 48 + 216 = 2.604 Takte angerechneter Arbeit.
Der gesamte A-Dienst hat dabei Gewicht null. Bei m bereits ausgeführten
Pulsen gilt für die angerechnete Arbeit t bis zur betrachteten Buchung
also t ≤ F + mB. Die physische Dienstfrist bleibt unverändert.

## Automatische Prüfung einer Linienfolge

`allowance(key,N,E)` liefert das größte Verhältnis in ganzen ECMP-
Einheiten, für das die Linie allein W ≥ B |E| (1 + ρ) erfüllt. Hier
bezeichnet ρ das Verhältnis zwischen null und eins. Ein negatives
Ergebnis verfehlt bereits die Rechnung ohne Zusatz. Bei fünf X mit
einem E verbleiben selbst bei vollem Verhältnis 5 × 1.045 + 46 − 54
− 2 × 2.604 = 9 Takte. Für beliebige Folgen einzeln passender Linien
ist der unten definierte Überschuss D null.

`bound(lines, repeat=True)` braucht pro Linie nur den Pfad `X`, `XYZ`
oder `any`, die Primärschritte N, die signierte E-Zahl und die
ECMP-Obergrenze in ganzen Einheiten. Die Rechnung ist linear in der
Zahl der Linien. Eine dichte einzelne Linie ist erlaubt. Die Prüfung
läuft für beide Orientierungen getrennt.

* Für eine gleichgerichtete Grundbuchung verwende v = 1 + ρ, sonst
  v = −1. Wegen des [fortlaufenden ECMP-Rests](../solo_signed_service.md)
  beträgt der gerichtete Zugang eines Buchungsfensters höchstens
  ⌈Σv⌉, unabhängig von den einzelnen Überträgen.
* Berechne je vollständige Linie d = Bev − W. Für E-freie Linien
  entfällt dieser Beitrag. D sei die größte Summe über eine
  zusammenhängende Folge solcher d, einschließlich der leeren Folge.
  Nach jeder Linie genügt es, die laufende Summe bei negativem Wert
  auf null zu setzen und ihren höchsten Wert zu speichern.
* Bei Wiederholung lehnt der Prüfer eine positive Periodensumme ab.
  Andernfalls kann jede vollständige Periode aus einem betrachteten
  Fenster entfernt werden, ohne dessen Summe zu verkleinern. Zwei
  Durchläufe erfassen alle Übergänge.

Für ein Fenster von k Buchungen rechnen wir die Abschnitte der ersten
k − 1 bis jeweils vor die folgende Buchung an. Innerhalb einer Linie
mit e Buchungen liegen die Abschnittsgrenzen bei ⌊jN/e⌋. Ein inneres
Stück mit a Buchungen enthält mehr als aN/e − 1 Slots. Es liefert
mindestens seinen Anteil aW/e abzüglich H. Ein Suffix bis zum
Linienende enthält sogar mindestens aN/e Slots, benötigt aber den
vollen Abzug von 54. Für beide unvollständigen Randlinien zusammen
genügen damit 1.045 + 54 Takte Abzug. Von ihrem d zählt jeweils
höchstens der positive Teil. Zusammen mit den vollständigen
Zwischenlinien ist das höchstens D, denn man kann einen negativen
Rand einfach weglassen. Liegt alles in einer einzigen Linie, reicht
dieselbe Schranke.

Der erste Buchungsslot kann schon begonnen haben. Wir streichen
seinen gesamten angesetzten Beitrag von höchstens H + c ≤ 1.091.
Damit gilt `t ≥ B Σv − D − 2.190` für die ersten k − 1 Buchungen.
Die letzte kostet noch höchstens 1 + ρmax. Mit der Pulsuntergrenze
⌈(t − F)/B⌉ und ⌈a⌉ − ⌈b⌉ ≤ ⌈a − b⌉ folgt für die gewählte Seite

    x ≤ U = 1 + ⌈1 + ρmax + (F + 2.190 + D) / B⌉.

Fehlt die gewählte Richtung ganz, genügt U = 0. Für die endliche
oder periodische Folge ist noch zu prüfen, dass U vorwärts höchstens
16.382 und L + U rückwärts höchstens 32.765 beträgt. Erst dann deckt
die Induktion alle Zulassungen ab. In der periodischen Beispielfolge
mit 28 Slots und vier E vorwärts an Achsenstellen, zwölf mit zwölf E
rückwärts ohne Flankenbedingung und 320 X mit acht E vorwärts gilt
bei höchstens 419.431 Einheiten −L − 19 ≤ q ≤ 11.

## Wiederholung

Die [Tests](step_capacity_clip_test.py) vergleichen alle Wege eines
kleinen Graphen unter 64 Öffnungsmustern mit der direkten Abrechnung.
Sie prüfen außerdem alle Teilfolgen von 1.024 Zahlenfolgen, alle
Buchungsfenster in 216 endlichen und 216 wiederholten Profilen sowie
Schwellen und beschädigte Eingaben. Im Verzeichnis
`research/task0032-ports` mit den [Referenzeingaben](../solo_auto.md#wiederholen)
ausführen.

```sh
python3 -B joint/step_capacity_clip.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_capacity_clip_test
```

Das Verfahren setzt die nach der Quantisierung tatsächlich ausgeführten
Schritte voraus. Es ist keine allgemeine Freigabe. `releaseProof=False`.
