# X44, gemeinsame Grenze für die nächste RX-Lücke ab N238

**Für 275 und 500 ms genügen dieselben bedingten Preise bis einschließlich
N254 und weiter bis N273.** Die [Auswertung](reloc_resume_bound.py)
nutzt die bereits vorhandenen [129 Sendefolgen](reloc_resume.md)
für #3006 und #1442 auf f37aed6b. Eine Lücke bedeutet hier eine
RX-Rückkehr ohne wartendes Byte. Sie kann mitten in einer Sendefolge liegen.

## Rechnung für eine Wartezeit

x ist das erste sichtbare Byteende nach einer solchen Lücke. Ein Ende
genau bei RETI zählt noch zur laufenden Wartezeit. Bis zur ersten neuen
Lücke, längstens bis x + 1.280, seien die folgenden Bedingungen erfüllt.

* Wacher AVR mit 16 MHz, fehlerfreie Rahmen mit mindestens 640 Takten
  Abstand, durchgehender RX-Freigabe, ohne fremden Leser und mit zwei
  freien Ringplätzen. Bis unmittelbar vor x + 1.280 können höchstens
  zwei neue Rahmen enden.
* Regulärer Druck mit I = 36, DIR = 40, intakter Heizfreigabe und den
  [Timerbedingungen von D](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/solo6.md)
  für B zu 632, bei ADC-Veröffentlichung 992. Dazu gehören die gültige
  PWM- und ADC-Vorgeschichte und höchstens eine TOV3-Quittierung je B.
  Nur Timer1 lässt Verschachtelung zu und sperrt sich selbst.
* Je höchstens ein COMPA (A), COMPB (B) und Überlauf (O) mit Flag vor
  x + 1.280 und RETI nach x. Das zählt auch angeschnittene Dienste und
  später als die beobachtete Lücke fällige Flags. Für ein bereits
  laufendes B wird die von der Auswahl bis x verbrauchte Zeit abgezogen.
  Eine zweite A-Freigabe im Fenster ist gesondert auszuschließen.
  [D für acht Eintrittstakte](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/tail_rx.md)
  liefert 231 für A, 85 für O und 82 für RX.
* U umfasst die gesamte restliche CPU-Zeit bis zum genannten Schnitt,
  also Timer1-Eigenarbeit, Vordergrund einschließlich Fortsetzungen
  und einen etwaigen TX-Rest. Verschachtelte Dienste zählen jeweils nur einmal.

Gilt **U + A + B + O ≤ 1.115**, muss die Lücke vor x + 1.280 liegen.
Sonst wären 1.280 Takte zu belegen, während einschließlich zweier
RX-Dienste höchstens 1.115 + 164 = 1.279 möglich sind. Das Ergebnis
unterscheidet nicht zwischen einer und zwei erforderlichen Lesungen.

## Vorliegende Fahrten

Der Prüfer integriert U zwischen den abgeschlossenen IRQ-Abschnitten,
prüft die Anzahl der möglichen Verdränger am Flagkalender und setzt
für sie die obigen Preise an. Alle Maxima sind in CPU-Takten.

| Pause | Bis | Wartezeiten | Davon mit zwei Lesungen | U | U + A | Gesamtrechnung einschließlich 2 RX |
|---:|---|---:|---:|---:|---:|---:|
| 275 ms | N254 | 374 | 0 | 214 | 445 | 1.242 |
| 500 ms | N254 | 373 | 1 | 296 | 337 | 1.133 |
| 275 ms | N273 | 760 | 0 | 214 | 445 | 1.245 |
| 500 ms | N273 | 758 | 2 | 296 | 393 | 1.133 |

Bei 275 ms sind am 19. Byte N241 bereits 329 Takte von B33632 verbraucht.
Die Rechnung ergibt 994. Ohne Abzug wären es 1.323. Bei 500 ms
beginnt das einzige Paar bis N254 am 16. Byte N242. Die UART liest
bei +636 und +719 ab x. Trotz erster Lesung vor +640 kehrt RX erst
danach zurück. Die zweite Rückkehr bei +768 ist rückstandsfrei.

Über alle vier Fahrten ergeben sich 3.031 Wartezeiten mit neun Paaren.
Die Rechnung mit den D-Preisen reicht bei 0 ms einmal in N253 und
zweimal in N263 und bei 200 ms je einmal in N243 und N265 nicht aus.
In N253 ergibt sich genau 1.280. Das ist keine beobachtete Fristverletzung.
Für alle 129 Folgen zusammen genügte alternativ U + A ≤ 472 und B ≤ 558
wegen 472 + 558 + 85 + 164 = 1.279. In den geprüften Fenstern kostet B
tatsächlich höchstens 488, außerhalb kommt auch 592 vor.

Die Obergrenzen für U und die engere B-Grenze sind **Spurbefunde**.
Der [gemeinsame Vorlauf](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/v2_cut.md)
bestimmt weder die späteren Timerphasen noch U. Ds
[4.084 ab TX](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/x_pair.md)
setzen einen bestimmten Timer1-Pfad und höchstens zwei Enden bis zur
Grenze voraus. Die Rechnung für das letzte Byte schließt weitere
Enden aus. Daraus folgt keine Freigabe beliebiger Phasen oder Pausen.

Mit denselben Eingaben wie in [reloc_resume](reloc_resume.md), ohne neue Aufnahme

```sh
python3 -B reloc_resume_bound.py "$SHORT" "$V2" "$SHORT_NATIVE" "$V2_NATIVE" "$ARDUINO" "$NATIVE"
```

SHA-256 der Ergebniszeile mit LF
`34f2206b2efd11ac2c2b56131cb7a3e27f2af2282ebb62d8314c5a720df2817c`.
