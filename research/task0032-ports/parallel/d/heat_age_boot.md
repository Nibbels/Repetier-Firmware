# Erster Temperaturtick auf f37aed6b

**Bis zur ersten regulären Tickmeldung reichen auch bei einzelnen
ausgelassenen ADC-Übernahmen die vollständig bedienten B für
alle drei Messpositionen.** Die erste wirksame Wandlung ist schon
bei B₁ beendet. B₆₄ genügt für den TOV3-Vorlauf. Eine erste mit
gültigem Anfangsstempel gebildete Charge der Position 0 braucht
128 erfolgreiche Übernahmen und liegt spätestens nach B₂₅₅ vor.
Der erste reguläre Temperaturtick kommt erst in B₃₉₁.

[Verknüpfte X44-Programme auf f37aed6b](x_pair.md#abschluss-auf-f37aed6b).
B₁ ist der erste wirksame COMPB nach der Einrichtung. Alle Zeiten
sind CPU-Takte bei 16 MHz. Die Rechnung setzt den normalen
Initialisierungsweg auf beiden Bildern voraus. Sie ist keine
Messung vom Reset bis zur ersten Freigabe. Die [Timerbedingungen](solo6.md),
[Messbedingungen](heat_age.md) und die jeweiligen Bedingungen
der betrachteten B-Klasse gelten ab dem ersten Dienst, mit der
hier begründeten Vorgeschichte.

## Aufwärmzeit und erste Auswahlen

[Der Prüfer](heat_age_boot.py) liest beide ELFs, die disassemblierten
Befehle und die Zähleradressen. Der normale Start führt über das
Löschen von BSS, Timer0 mit OCR0B = 64 und zunächst alleiniger
Überlauffreigabe. Timer1 sowie COMPA und COMPB bleiben bis zur
jeweiligen Einrichtung gesperrt. Keine fremden Registerzugriffe,
keine Bedienung uninitialisierter Kanäle, keine Rücksetzung oder
Unterbrechung der Uhren. Es gelten die reguläre Rückkehr aller
Aufrufe und die geprüfte Registerbelegung.

Bei 0x5f4a beginnt die Dummywandlung. Der Start wartet ab 0x5f4e
auf den Abschluss, verwirft den Messwert und startet bei 0x5f8c
die erste warme Einzelwandlung. Im normalen Pfad folgen bei
0x603e und 0x6048 zwei Aufrufe mit je 5.000 µs. Die Routine bei
0xff46 vervierfacht den Parameter und führt die Schleife mit
SBIW und BRNE je 20.000 Mal aus. Allein diese Schleifen kosten
2 × (4 × 20.000 − 1) = **159.998** eigene Takte. Für die fertige
Wandlung sind höchstens **1.792** nötig. Die genaue vergangene
Zeit kann länger sein. Es entsteht keine zusätzliche Wartepflicht
für B₁.

Zeitnull ist das Ende der TOV3-Löschung bei 0x6146, nach Anhalten
und Rücksetzen von Timer3. Dessen Start mit Teiler 256 folgt bei
0x614a. Bis zum Ende der OCF0B-Löschung bei 0x616c vergehen 19
eigene Takte. Zwischen SREG bei 0x6154 und einschließlich der CLI
bei 0x616a sind neun Befehle unterbrechbar. Es können nur Überlauf,
RX und TX eintreten. Sie öffnen selbst keine Interrupts. Aus dem
IRQ-Bericht von #3006 einschließlich zehn Takten Eintritt und
der [Vektorprüfung beider Programme](x_pair.md) reichen je 90.
Damit ergeben sich 19 + 9 × 90 = **829**. Die Freigabe von COMPB
bei 0x6174 erfolgt noch unter CLI vor der von Timer1 bei 0x619e.

Bis zum ersten wirksamen B-Flag zählt ein ganzer Umlauf mit
16.384. Der Gleichstand beim Löschen darf den ersten Treffer
stehen lassen oder auf den nächsten verschieben. Danach muss
das ordentliche B-Raster gelten. Ab Zeitnull ergeben sich

* bis zum ersten wirksamen Flag höchstens **17.213**,
* bis Ende von B₆₄ höchstens **280.860** mit 63 weiteren
  Rasterintervallen und dem groben Zuschlag 4.032 + 1.567,
* bis zum ersten Temperaturtick-Flag höchstens **1.614.653**
  mit 390 weiteren Rasterintervallen,
* bis zur Ausführung des zugehörigen STS höchstens **1.618.934**
  einschließlich der [4.281 Takte bis zur Meldung](heat_age.md).

Für den Beginn der [Einmalbedingung](b_once.md) genügt schon
die zweite Grenze unter 16.777.216. Bis dahin kann es keinen
zweiten Timer3-Überlauf geben. Für einen ersten möglichen
B-Fristfehler müssen nur die früheren Dienste fristgerecht
gewesen sein. Nach einer Übernahme steht das nächste Ergebnis
spätestens beim übernächsten B bereit. Selbst grob genügen
4.032 + 1.567 + 1.792 < 8.192. Jedes spätere Fenster von
64 fristgerechten B enthält damit eine Veröffentlichung samt
Timer3-Prüfung. Das Argument braucht den gültigen TOV3-Zustand,
keine schon bewiesene enge B-Obergrenze zum Start.

## Erste verwendbare Messung

Positionen und Zähler beginnen bei null. Die Kanaltabelle bei
0x1db6 enthält 13, 15 und 12. `heaterBatchValid` wird bei
0x5f40 gelöscht. Seine Prüfung bei 0x2b908 überspringt bei der
ersten Veröffentlichung den alten Stempel. Diese Veröffentlichung
erzeugt die Zeitbasis für die **folgende** Charge. Vorausgesetzt
sind gültige Zeitproben, normale Messwerte und keine Widerrufe.
Die Tabelle sagt nur etwas über die zeitliche Eignung der
Messpositionen. Die dritte Messposition ist kein dritter geregelter
Heizausgang.

| Position | Erforderliche Übernahmen ab Start | Frühester B | Spätester B |
|---|---:|---:|---:|
| 0, erster Wert ohne gültigen Anfangsstempel | 32 | 32 | 63 |
| 1, erster gestempelter Wert | 64 | 64 | 127 |
| 2, erster gestempelter Wert | 96 | 96 | 191 |
| 0, erster gestempelter Wert | 128 | 128 | 255 |

Die Übernahme Nummer k liegt zwischen Bₖ und B₂ₖ₋₁. Für den
Abschluss von B₂₅₅ genügen 17.213 + 254 × 4.096 + 3.834 +
1.402 = **1.062.833**. Zwischen diesem Abschluss und dem
Flag von B₃₉₁ liegen mindestens 136 × 4.096 − 3.834 − 1.402 =
**551.820**. Hier kürzt sich die gemeinsame Zeit des ersten
wirksamen B heraus. Beim Regler zählt jeweils die dann jüngste
Charge, einschließlich zwischenzeitlicher Erneuerungen.

## Timer5 beim ersten Durchgang

Beim regulären Start beginnt die separate Fortschrittsuhr bei
0x6240 mit Zähler null, OCR5A = 12.500 und Teiler 256. Sie wird
erst nach dem oben festgelegten Zeitnullpunkt gestartet. Falls
der erste Tick der erste Fortschrittsnachweis sein muss, genügt
als gemeinsame Frist ab B₃₉₁-Flag **1.584.067** für die vollständige
erste Erneuerung. Es gilt 1.614.653 + 1.584.067 = 12.495 × 256.
Die aktive Uhr, der tatsächliche Aufruf und der erfolgreiche
vollständige Durchgang müssen belegt werden. Insbesondere belegt
das Posten des Ticks keinen Aufruf. Ab zwei regelmäßigen Ticks gilt
die [eigene Folgefrist](heat_age.md) von 1.597.184. Andere Wege
wie Autokalibrierung, Wiederherstellung und Abbruch bleiben getrennt.

## Wiederholung

Wie [bei der Altersprüfung](heat_age.md#wiederholung) mit denselben
Eingaben. [Drei Tests](heat_age_boot_test.py) prüfen die früheste
und späteste Übernahmefolge, alle ersten Flagverzögerungen bis
zum ganzen Umlauf und die strikte Timer5-Grenze.

```sh
python3 -B -m parallel.d.heat_age_boot 3006.zip 1442.zip "$OUT/solo6.json" "$OUT/heat_age_linked.json"
python3 -B -m unittest parallel.d.heat_age_boot_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`0e207b52dc5d3c057c55ab9746125a32282291c2332b94727ee27b7071d55289`.
