# X44 · Zwischen einem und fünf Z-Vergleichen vor der Heizfreigabe

**Bei einer frischen E-Freigabe ohne mitgebrachte Wartezeit scheidet
die gesuchte Pulsfolge an allen fünf Einstiegen aus.** Bei einem
schon laufenden E-Timer bleiben unter den engeren Bedingungen
acht von 60 Startzuständen offen. Das sind Fälle einer Zeitrechnung.
Sie bezeichnen weder weitere Adresspaare noch eine Wahrscheinlichkeit.
Der [vorbereitete Zeitverlauf](wait_prior.md) bleibt enthalten.

## Welche Pulsfolge zählt

Die unveränderte [Heizphase](wait_phase.md) verlangt einen Rückpuls mit
Auswahl zwischen −1.785 und −1.720 und einen weiteren Rückpuls danach.
Null ist der Eintritt in die Heizfunktion. Die Probe im ersten Puls
sieht TCNT0 = 188 und stellt OCR0A auf 225. Verglichen wird nur diese
Folge am Paar `0xec26 × 0xe438` mit E-Intervall 36.

Am Einstieg liegt ein Z-Vergleich vor. Bis einschließlich Vergleich
16 folgen nur die regulären [Z-Wartewege](wait_zbound.md) ohne
Z-Flanke. Am ersten Treffer läuft kein Timer1, A, B oder Überlauf,
kein altes B oder Überlaufflag wartet. A darf bereits fällig sein.
Es gelten der [warme PWM-Betrieb](wait_counts.md) mit B bis 423,
RX bis 82, TX bis 74 und die [Dienstbedingungen](wait_end.md) ohne
weitere Interruptquellen. A ist aktiv, die Richtung ist bekannt oder
muss eingestellt werden. Kein Eingriff, Reset, Entleeren, Wiederanlauf
oder weiterer Auftrag bis zum zweiten Puls. Die Zeitrechnung verfolgt
nur die Auswahl des ersten dieser beiden Pulse. Eine Rechengrenze
nach null entscheidet keinen realen Verlauf nach dem Heizaufruf.

Der [Prüfer](wait_span.py) unterscheidet zwei oder drei ausstehende
Rückschritte, passende oder zu ändernde Richtung und ein Restwort
von 0, 36 oder 40. Pro Einstieg ergeben sich zwölf Zustände.
W bezeichnet das Abarbeiten eines Restworts, D die Richtungswahl,
P einen Puls. Die Zahl nach dem Bindestrich nennt den Restwert
am Einstieg. Bei drei offenen Schritten prüft der Lauf sowohl
den ersten als auch den zweiten als möglichen Zielpuls.

| Einstieg | Takt | Offene Fälle mit kurzer Lücke ab 15 | Mit kurzer Lücke ab 14 |
|---|---:|---|---|
| 12 | −14.965 | keine | keine |
| 13 | −11.964 | DPP-0, WDPP-36, WDPP-40 | WDPP-36, WDPP-40 |
| 14 | −8.963 | WDP-40, DPP-0, WDPP-40 | DPP-0 |
| 15 | −5.962 | DP-0, PP-0, DPP-0 | DP-0, PP-0, DPP-0 |
| 16 | −2.961 | P-0, PP-0 | P-0, PP-0 |

## Zeit bis zur Auswahl

* Die [neun Reglerwege](wait_supply.md) haben höchstens eine
  Vordergrundlücke über 163. Sie kostet 381 und endet spätestens
  6.220 eigene Takte vor null. Außerhalb dieser Wege gilt die
  163er-Grenze als Voraussetzung. Die letzte Spalte verlangt
  zusätzlich zwei vor null ausgeführte B-Dienste zu −5.376
  und −1.280. Würde die lange Lücke bis Vergleich 14 reichen,
  müssten danach noch die Vergleiche 15 und 16, beide B und der
  Zielpuls liegen. Ihr Ende läge damit spätestens bei
  −6.220 − 2 × 1.038 − 2 × 232 − 231 = **−8.991**.
  Damit ist sie schon vor Vergleich 14 vorbei. Diese Rechnung
  wird nur für einen Einstieg bei oder vor 14 benötigt.
* Bei dauerhaft sichtbarem A-Flag gilt die [allgemeine
  Auswahlfrist](wait_end.md) von 1.359 Takten und einmalig bis
  zu 218 zusätzlich. Der Prüfer berechnet eine Gesamtschranke und
  unabhängig davon eine Einzelgrenze je Dienst. Der Abstand von
  Auswahl zu Auswahl beträgt [mindestens 2.470](../advance/spacing.md).
* Ein Flag vor Treffer +430 gewinnt noch in den Öffnungen. Vor
  +165 ist die erste garantiert. Sonst kann noch ein niedrigerer
  Dienst und eine Lücke von höchstens 197 eigenen Takten dazwischen
  liegen. Ein weiterer Takt deckt Gleichzeitigkeit ab. Die erste
  Öffnung liegt spätestens bei Treffer plus Restdienst, Vordergrundlücke
  und 165. Ein früheres A ist bei Fälligkeit bis +430 schon vor
  dem Treffer zurückgekehrt, da zwischen RETI und nächster Auswahl
  die volle autonome Timerwartezeit liegt.
* Als Rest genügen am Einstieg 111 Takte und bei 15 und 16 wegen
  des [abgerechneten alten B](wait_bridge.md) und erledigten
  Überlaufs 82. Zwischenzeitlich sind bis 423 möglich. Ist A
  vor der ersten Öffnung fällig, kann ein B am Treffer nur
  noch laufen, wenn seine Auswahl spätestens zur A-Fälligkeit
  erfolgte. Ein niedrigerer Dienst nach der ersten Öffnung kann
  bis +430 kein neu fälliges B oder O sein.
* Ab Auswahl lesen W, D und P den Zähler nach 110, 136 und 184 Takten.
  Einschließlich RETI kosten sie 156, 183 und 231. Zur Zählerprobe
  kommt ein Takt Reserve. Ab der letzten 64er-Grenze bis zur Probe
  sind Rest + 2, 42 bzw. 38 Ticks bis zum Flag nötig. Die Rechnung
  berücksichtigt den Überlauf auch bei negativen Zeiten.

## Alte Ziele und neue Freigaben

Am Vergleich 16 bleiben **OCR0A 173 bis 185** für einen als Nächstes
auszuführenden Zielpuls. Ein älteres Flag gewinnt zu früh. Das nächste
spätere Flag käme nach dem Ziel. Die vorbereitete 184 liefert das Flag
bei −1.792 und der dortige Puls bei −1.733 liegt im Fenster.

Die Prüfung von `startTimer` beginnt mit gesperrtem A und allen 256
Differenzen zwischen Ziel und Zähler. Bei 0 und 1 bleibt das Ziel,
ebenso ein vorhandenes Restwort. Sonst verbraucht der Start den Rest
und schreibt je nach Eingang 2, 37 oder 41 als Abstand. **Rest null
nach dem Start allein reicht daher nicht aus.** Bis zum Einschalten
verstreichen nach der Probe 8, 26 oder 46 Takte.

Wenn das Restwort bereits vor der Freigabe null war, die Freigabe
beim Einstieg abgeschlossen ist und seither noch kein A gewählt
wurde, ist das Flag spätestens nach drei Ticks fällig. In der
letzten Tabellenspalte bleibt damit keiner der 20 Fälle mit
Rest null offen. Ohne die engere Lücke ab 14 bleibt dort DPP-0.

## Wiederholung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_span_test
python3 -B joint/wait_span.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der getrennte Lauf vergleicht 4.608 Starts, 51 Dienste aus 18
Vorbereitungen und neun Reglerverläufe je Bild. Alle vier Programme
stimmen an 3.109 gelesenen Befehlsadressen und in den Berichten
überein. SHA-256 der sortierten JSON-Zeile mit LF ist
`1a9e8fa55d0a982a181d6544438a811de63cae0f3218b918cf425077e7a84075`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
