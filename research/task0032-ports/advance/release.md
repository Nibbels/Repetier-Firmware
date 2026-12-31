# H1 · E-Pulse ab der letzten Vorhaltfreigabe

**Spätestens 52.881 CPU-Takte (3,305 ms bei 16 MHz) nach der Freigabe
ist der bei Freigabe ausführbare E-Saldo vollständig bedient.** Dafür
muss `drain()` noch nicht aufgerufen worden sein. Ausschließlich ein
von Anfang an gehaltener Einzelschritt kann weiter auf die Entleerung
warten. Bei einem späten Aufruf kann dieser eine Schritt auch noch
nach 52.881 Takten erfolgen.

Die Tabelle zählt bis zur letzten steigenden E-Flanke. Die rechte
Spalte nennt einen hinreichenden Zeitpunkt für den Eintritt in
`drain()`, damit die gleiche Frist bei I = 40 auch für den gehaltenen
Einzelschritt gilt. Nullpunkt ist das Ende der gesperrten
Veröffentlichung des Vorhalts null unmittelbar vor dem SEI bei
`0x31318` auf Arduino #2995.

| Profil | Saldo bei Freigabe | Ausführbar, I = 36 | Ausführbar, I = 40 | Entleerung bis, I = 40 |
|---|---:|---:|---:|---:|
| Kurze Linien | −6 bis +1 | 44.679 | 45.959 | 27.429 |
| Gemischt | −7 bis +1 | 51.345 | 52.881 | 34.351 |
| 80 mm | −4 bis +1 | 31.347 | 32.115 | 13.585 |

Es gelten die [Bedingungen am stehenden X-Ende](terminal.md) und
der [durchgehende E-Dienst](interval.md) mit festem I von 36 bis 40,
vorwärts gebuchter Grundmenge einschließlich ECMP, anfangs
ausgeglichener Bilanz und ohne Reset. Ab der letzten inneren
Vorhaltänderung bleiben Grundmenge und Vorhalt bis zur Freigabe
konstant. In den letzten zwei X-Slots gibt es bei e/N ≤ 3/7 keine
Grundbuchung. Bis zur Freigabe keine Entleerung. Danach kein neuer
Auftrag, Wechsel des Besitzers oder Abbruch der Entleerung.

## Ausführbarer Rest

Bei null Vorhalt sind q und der offene Saldo gleich. Mindestens zwei
Schritte oder ein Schritt in passender Richtung sind ausführbar.
Die E-Uhr ist dafür bei Freigabe schon aktiv. Eine Änderung des Vorhalts
aktiviert sie bei Bedarf. Ohne Änderung greift die bisherige Aktivierung.
Nach einem Puls passt die Richtung auch für einen letzten Einzelpuls.
Ein eingeschobenes `drain()` setzt bei offenem Saldo das Entleerungsbit.
Der Vorhalt bleibt null und eine laufende Uhr behält ihren Vergleich.
Die Sperrzeiten des Vordergrunds sind im Dienstpreis enthalten.

Sei M der Betrag der unteren Saldogrenze aus der Tabelle. Für q < 0
ist früher bereits ein positiver E-Puls erfolgt. Ohne Reset bleibt das
Restwort bei jeder abgeschlossenen Übergabe [null](../joint/wait_settle.md).
Die Uhr kann trotzdem noch auf ihren nächsten Vergleich warten.
Bei R = 4.234 Takten für den Dienst kosten ein altes Ziel oder die
Wartezeit nach der Richtungswahl höchstens A = 42 × 64 + R = 6.922
Takte. Ein frischer Start ohne Restwort braucht höchstens
C = 3 × 64 + R = 4.426. Das übernommene Ziel liegt höchstens einen
Tick voraus, ein neues zwei. Jeweils ein weiterer Tick deckt das Flag.

* Bei q = −M war vor der Freigabe noch ein negativer Saldo offen.
  Der Vorhalt ist höchstens ⌈676 × Faktor / 65.536⌉ = M − 1. Im
  letzten konstanten Abschnitt kann sich dieser Saldo nur null nähern.
  Er war also durchgehend negativ, mindestens 47.338 − 19.551 =
  27.787 Takte lang.
* Ist die Richtung am Ende noch vorwärts, kann bei diesem negativen
  Saldo kein Rückpuls oder Wechsel auf rückwärts erfolgt sein. Für den
  ersten Dienst hätten A + 1 Takte gereicht. Bei mindestens zwei
  Rückschritten hätte dieser die Richtung gewechselt, bei einem
  einzelnen die Uhr abgeschaltet. Damit bleibt nur der einzelne
  Gegenschritt bei ausgeschalteter Uhr. Die Freigabe startet sie
  frisch. Der erste Rückpuls kostet bis zu C + A + 1 = **11.349**.
  Ist die Richtung schon rückwärts, reichen A + 1.
* Für höchstens M − 1 Rückschritte sind selbst mit altem Ziel und
  Richtungswechsel bis zum ersten Puls 2 A + 1 = 13.845 Takte
  ausreichend. Jeder weitere kostet B = (I + 2) × 64 + R ≥ 6.666.
  Es gilt A − C = 2.496 < B. Der größere Saldo bestimmt deshalb die
  Grenze L = 11.349 + (M − 1) B. Für einen ausführbaren Vorwärtsschritt
  genügen mit möglichem altem Restwort die bisherigen 18.530 − 323 =
  18.207 Takte ab abgeschlossener Aktivierung.

## Gehaltener Einzelschritt

Sei δ die Zeit bis zum Eintritt in `drain()`. Für einen Schritt ohne
passende Richtung gilt die [bisherige Frist](terminal.md) von 18.530
Takten ab Eintritt. Über sämtliche Salden genügen damit
**max(L, δ + 18.530)** ab Freigabe.

Ist seit dem letzten Reset bereits ein E-Puls erfolgt, genügen sogar
**max(L, δ + 11.672)**. Bei δ > 6.923 ist eine etwa noch aktive Uhr für
den gehaltenen Schritt bereits aus. Mit Restwort null kostet ein
Neustart samt Richtungswechsel höchstens 323 + 11.349 Takte. Für
δ ≤ 6.923 passen selbst 6.923 + 323 + 13.845 = 21.091 in die kleinste
Frist L. Beim gemischten Profil mit I = 40 steigt die zulässige Zeit
bis zur Entleerung damit von 34.351 auf 41.209 Takte.

## Vom erfolgreichen Test bis zum Aufruf

In `Commands::waitForMotion(AllOutputs, …)` zählt der
[Prüfer](release.py) ab der CLI bei `0x9fe0` bis zum Eintritt über
den CALL bei `0xa046`. Es gelten die reguläre Vordergrundausführung,
eine leere Queue, kein Fehler, Scan, Pausenzustand oder Direktauftrag.
Die Z-Prüfung muss gerade in diesem Durchlauf kein Warten verlangen.
Die verschachtelte Sperre erhält die äußere. In diesem Abschnitt kann
kein IRQ zusätzliche Zeit verbrauchen.

| Z-Korrekturziel minus ausgeführte Korrektur | Takte bei Aufruf |
|---|---|
| Null | 60, 89, 91 |
| Negativ | 60, 129, 148, 150 |
| Positiv | 60, 139, 141, 148, 150 |

Die Verzweigungen unterscheiden Motorbereitschaft, Referenzzustand,
Null und Vorzeichen der gültigen Differenz, die jeweils relevante
Weggrenze und den Endschalter. Bei positiver Differenz wird zuerst
die Softwaregrenze geprüft. Bei negativer Differenz wählt der
Referenzzustand zwischen Überfahrgrenze und Schalter. Nur ein
Schalter je Weg ist relevant. Die 72 vorbereiteten Fälle durchlaufen
diese Entscheidungen mit 55 Aufrufen und 17 Wartefällen. Vier
weitere Gegenproben unterdrücken den Aufruf durch belegte Queue,
Pause, Direktfahrt oder `QueueAndZ`.

Bei ausgeglichener Z-Korrektur genügt für das gemischte Profil mit
I = 40 ein erfolgreicher Testbeginn bis 34.351 − 91 = **34.260**,
bei vorherigem E-Puls bis **41.118** Takte. Ohne Gleichheit sind
34.201 bzw. 41.059 hinreichend. Bis zu dieser erfolgreichen CLI
fehlt eine allgemeine Zeitgrenze. Es gibt keine Frist für die
Ankunft von M400, die Rückkehr aus den periodischen Aufgaben oder
die Erfüllung der Wartebedingungen in der untersuchten Familie.
Ein Stillstand allein erzwingt keinen Aufruf.

## Nachprüfung

Nach der [Endrechnung](terminal.md) mit denselben Eingaben aus
`research/task0032-ports` ausführen.

```sh
python3 -B -m unittest advance.release_test
python3 -B advance/release.py "$W/source" "$W/2995.zip"
```

Der verknüpfte Lauf umfasst 4.104 vorbereitete Übergänge mit 944
gehaltenen Salden und 7.164 Pulsen. Er stellt die Entleerung vor
jeden Dienst oder wartet auf die Abschaltung. Beim höchsten
Rückstand prüft er zusätzlich alle 256 Differenzen zum alten Ziel.
Zwischen Aufrufen vergeht keine simulierte Peripheriezeit. Die
[Tests](release_test.py) prüfen auch den alten aktiven Vergleich,
die Gleichheit an den Fristen und den Verlust der engeren Grenze
ohne Abschaltung der alten Uhr. SHA-256 der sortierten JSON-Zeile
mit LF ist `6ffc9351eeb451755db4621d6417a2ed3d590fa722f4f2c03f7063add9c6013f`.
Keine Aussage zur tatsächlichen Lastgeschichte oder Mechanik.
`releaseProof=False`.
