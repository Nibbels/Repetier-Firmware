# Erforderlicher E-Dienst bei positiver XY-Deposition

**Vier Primärschritte je E-Grundbuchung reichen für die Aufnahme mit
Advance unter den unten genannten Bedingungen.** Dann gilt
−L−6 ≤ q ≤ 6 für den Saldo q = offen − Vorhalt und 0 ≤ Vorhalt ≤ L.
Die beiden [untersuchten Mischfahrten](revised_mix.md) enthalten auch
dichtere Stücke. Die Fenster über den gesamten Block behandeln sie
gesondert. Alle Angaben gelten zur Diagnose der beiden fehlgeschlagenen
Bauwege von `28e18589`. Keine gemeinsame IRQ- oder Druckfreigabe.

Der [Prüfer](revised_credit.py) verwendet die
[gerichteten Buchungsfenster](density.md#schranken-über-alle-buchungsfenster)
mit denselben Voraussetzungen zu Bewegung, Queue, Energie, Uhren und
Besitz. Nur positive Grundbuchungen mit XY tragen bis zu 419.431
ECMP-Einheiten von 2⁻²³ bei. Durchgehend normalisierter Rest,
ausgeglichener Start, festes I = 36 bis 40. Kein Eingriff,
Besitzerwechsel, Stoppbremsen, Fehler oder Überfahren.
Für die beiden Blöcke gelten L = 37 bzw. 139. Die realen Zeitgrenzen
in CPU-Takten bei 16 MHz bleiben von der angerechneten Arbeit getrennt.

## Aufnahme ohne feste globale Auswahlfrist

Beide Graphen liefern dieselben Zahlen. Ein produktiver Timer1 auf
einer Linie mit aktiver E-Achse erreicht das Dekrement bei `0x2d8e4`
genau einmal. Die Suche prüft die Selbstsperre, lässt X, Y, Z und
das Linienende frei und verlangt an den aufgelisteten Verzweigungen
die oben genannten Bedingungen einschließlich aktiver Advance-Ausgabe.
Mit dem [Verfahren der gekürzten Arbeit](../../joint/step_capacity_clip.md)
bleiben **mindestens 801 Takte** je Slot, auch am Linienende. Zwischen
Pflichtöffnungen zählen höchstens 216 tatsächliche eigene Timer1-Takte.
Die ersten 118 bis `0xe7a4` und höchstens 98 ab letzter Öffnung
halten diese Grenze auch über den Aufrufwechsel ein. Andere Arbeit
zählt null. Im Fenster wird einmal 801 abgezogen, da der erste Slot
schon begonnen haben kann.

Sobald wenigstens zwei Schritte derselben Richtung offen sind, muss
die Aktivierung noch im geschlossenen Abschnitt erfolgen oder COMPA
bereits scharf sein. Die Anforderung muss bestehen bleiben. Ein
fälliger A muss bei fortbestehender Freigabe spätestens an der nächsten
Pflichtöffnung des selbstgesperrten Timer1 bedient werden. Dazu
gehören auch die intakten Vergleiche, Flaglöschungen und der alte
Rest von höchstens 40 Timer0-Ticks. Bei einem scharfen Timer muss
bereits ein gültiges Ziel oder ein fälliges Flag vorliegen.

* Bis zur Freigabe zählt höchstens eine Strecke von 216. Der erste
  Vergleich kann alten Rest verbrauchen, ein weiterer DIR setzen und
  der dritte muss spätestens pulsen. Ein positiver Rest bis 40 wird
  in einem Stück abgezogen. Pro Vergleich reichen höchstens 42 × 64
  bis zum Flag, vier Takte Unsicherheit und 216 bis zur nächsten
  Pflichtöffnung. Die COMPA selbst hat Gewicht null. Damit reichen
  **8.940 angerechnete Takte bis zum ersten Puls**.
* Für weitere Pulse bei fortbestehender Richtung reichen jeweils
  (I+2) × 64 + 4 + 216 ≤ 2.908. Vier volle Slots geben 3.204. Das ist
  mehr als 2.908 × (1 + 419.431 / 2²³). Das schlechteste gleichgerichtete
  Fenster einschließlich des begonnenen Slots liefert die obere
  Grenze sechs. Rückwärts kommt die Vorhaltsgrenze L hinzu. Selbst
  für L = 16.383 bleibt Platz für die nächste Zweierreservierung.

Im Siebenerblock ist der Saldo vor dem Rückzug höchstens 47. Dann
ist der Vorhalt null. Angenommen, es käme bis zur letzten negativen
Buchung höchstens ein Rückpuls. Ab der 50. negativen Buchung wären
durchgehend wenigstens zwei Rückschritte offen. Die 19 ganzen inneren
Slots geben 15.219 Takte, mehr als 8.940 + 2.908 für zwei Rückpulse.
Damit muss DIR bereits rückwärts stehen. Eine abgeschlossene Leerung
folgt aus diesem Argument allein noch nicht.

## Trennung der Richtungen mit Zeitankern

Beide Programme ergeben eine maximale geschlossene Timer1-Strecke
von 1.378 und höchstens 262 für COMPA. Für die [wirklichen
Dienstzeiten](../../advance/interval.md) bleiben u. a. die Aktivierung
binnen 1.378, intakte CTC-Anker, alte Ziele binnen neun Takten
Freigabeaufwand und die Auswahl binnen 3.963 durch D abzusichern.
Das ergibt R = 4.234, B = (I+2) × 64 + R ≤ 6.922 und F = 19.585.

Am Y-Ende vor dem Rückzug gilt q ≤ 4 und bei der letzten negativen
Buchung q ≥ −57. Daher sind bereits mindestens 70 − 4 − 57 = 9
Rückpulse erfolgt. Bei passender DIR reichen 12.663 für den ersten
Puls und je 6.922 bis zu jedem weiteren einschließlich der letzten
leeren Bedienung. Der Timer ist spätestens nach 407.217 Takten aus.
Bis zur ersten stationären Vorschubbuchung vergehen mindestens
412.704 + 17.458 = 430.162. Es bleiben **22.945 Takte**. Auch bei
maximalem ECMP-Rest bucht diese E-Fahrt nur +1 je Schritt. Am Ende
der Vorschublinie sind höchstens 52 offen. Vor dem ersten X bleiben
davon höchstens 47, weil seine erste Frist fünf weitere Pulse erlaubt.

**Reserve für D.** Erhöht man allein die zulässige Zeit bis zur
COMPA-Auswahl auf S, gilt R = S + 262 + 9 und
F = 1.378 + 128 + R + 2 × (42 × 64 + R) + 1. Bei S = 4.230 ergibt
die neue Fensterrechnung höchstens 58 ausstehende Rückpulse und
mindestens acht bereits erfolgte. Mit DIR rückwärts endet die leere
Bedienung spätestens nach F + 57 × (42 × 64 + R) = 430.159 Takten.
Bei S = 4.231 sind es 430.219. Dann belegt diese Abschätzung keine
vollständige Leerung mehr. Die übrigen Zahlen verwenden S = 3.963.

## Reichweite der Blockgrenzen

| Block und Rechnung | q einschließlich Übergaben | q nach letztem produktiven Timer1 |
|---|---:|---:|
| Sieben, Arbeit | −73 bis +57 | −38 bis +50 |
| Sieben, Zeitanker | −57 bis +53 | −38 bis +43 |
| Dichter Schluss einmalig, Arbeit | −140 bis +161 | −140 bis +161 |
| Dichter Schluss einmalig, Zeitanker | −140 bis +152 | −140 bis +152 |

Für den Siebenerblock gilt auch periodische Wiederholung der
quantisierten Folge. Ab ununterbrochener Entleerung ohne neue
Buchungen und mit Aktivierung binnen 323 Takten ergibt die reale
Frist 18.530 + (max |q| − 1) × 6.922 höchstens 357.708 bzw. 309.254
Takte bis zum letzten Puls. Die Zeit bis zum Eintritt bleibt separat.

Beim dichten Schluss reicht die angerechnete Arbeit für ein
unbegrenztes Wiederholen nicht aus. Mit Zeitankern erhält man für
die wiederholte Folge −140 ≤ q ≤ 153. Vor dem Rückzug erlaubt diese
Rechnung jedoch bis zu +60. Der Beleg zur Trennung der Richtungen
gilt hier nur für den ersten Block aus ausgeglichenem Start. Eine
gleichbleibende Nettobilanz allein sichert den Rückzug nicht.

Ab `research/task0032-ports` unter Python 3.12 mit aktiven Assertions
und NetworkX 3.4.2 das Modul `parallel.b.revised_credit` mit denselben
drei Eingaben wie den [Zwei-Timer-Versuch](revised_mix.md) ausführen.
