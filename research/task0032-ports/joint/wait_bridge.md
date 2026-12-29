# X44 · Vom fünfzehnten zum sechzehnten Z-Vergleich

**Timer1 wird zwischen −2.961 und −2.874 gewählt.** Das ältere
COMPB bei −5.376 ist bis dahin selbst dann erledigt, wenn es erst
nach dem fünfzehnten Timer1 an die Reihe kommt. Die Rückkehrgrenze
−2.986 für Timer1 allein würde dafür nicht reichen.

Die Zeit zählt CPU-Takte bis zum Eintritt in die Heizfunktion bei
null. Der [Prüfer](wait_bridge.py) setzt die Bedingungen der
[fünf Z-Warteaufrufe](wait_zbound.md) fort. Weiterhin bleiben
Register, Stack, relevante Eingaben und die Reihenfolge der
Auswahlstellen erhalten. Der sechzehnte Aufruf verwendet den
gleichen vorbereiteten Wartezustand mit Gutschrift 48.016.
Zusätzlich gelten folgende Bedingungen.

* OCIE0A ist beim sechzehnten Aufruf gesetzt. Der
  [E-Schritt mit Intervall 36](wait_credit.md) dauert 231 Takte.
  Seine Auswahl liegt bei −1.785 bis −1.720. Alle früheren
  COMPA (A) gehören zur [autonomen Folge](../advance/spacing.md)
  ohne erneute Freigabe. Bis zur Auswahl des Schritts müssen nach
  dem vorigen A-RETI mindestens 2.321 Takte vergangen sein.
* Das [warme Raster](pwmprice.md) läuft weiter. COMPB (B) benötigt
  mit freier Timer3-Probe höchstens 691 Takte. A und B haben Vorrang
  vor Überlauf (O), RX und TX. Timer1 hat Vorrang vor allen fünf.
  Außer Timer1 werden die Dienste ohne Unterbrechung ausgeführt.
  Für RX reichen 82, für TX 74 Takte. Ein TX mit Markertreffer
  ist ausgeschlossen.
* Bis zur nächsten freien Stelle im Vordergrund vergehen höchstens
  163 eigene Takte, auch nach RETI. Der letzte Abschnitt bis null
  folgt einem der unten geprüften Reglerwege mit unveränderten
  Auswahlmöglichkeiten. Die [vorbereitete Ausführung](wait_prior.md)
  verwendet davon nur die erste Hotend-Erneuerung.

## Warum kein älteres B übrig bleibt

Ein O bei −13.632 gewinnt spätestens an der dritten Stelle des
dreizehnten Timer1. Bis zum nächsten O bei +2.752 bleibt das
Überlaufflag frei. Das B bei −9.472 ist spätestens während des
vierzehnten Aufrufs erledigt. Für das nächste B bei −5.376 gibt
es zwei Fälle.

1. Es gewinnt während des fünfzehnten Timer1. Alle seine Einschübe
   enden bis −5.962 + 2.368 = **−3.594**.
2. Es wartet noch nach Timer1. Die vorletzte Stelle P muss dann
   spätestens bei −5.376 liegen. Wäre B schon davor fällig, könnte
   nur A ihm bei P zuvorkommen. An der nächsten Stelle genau einen
   eigenen Takt später dürfte A noch nicht wieder gewinnen.

Im zweiten Fall ist B spätestens bei der Rückkehr in den Vordergrund
fällig, denn selbst der kürzeste Aufruf endet erst bei −4.924.
Ab P bis zur B-Auswahl oder einem zweiten A gelten folgende Grenzen.

| A gewinnt | Höchstens bis zur Auswahl | Takte |
|---|---|---:|
| An einer der beiden Stellen | 1 + 231 + 82 + 608 + 163 | 1.085 |
| Erst im Vordergrund oder gar nicht | 1 + 2 × 82 + 608 + 163 + 231 + 163 | 1.330 |

Beide Werte unterschreiten den Abstand zum nächsten A. Die 608
Takte sind der gesperrte Schluss des fünfzehnten Timer1.
Damit endet B spätestens bei −5.376 + 1.330 + 691 = **−3.355**.
Die [Gegenprobe](wait_bridge_test.py) zählt beide Reihenfolgen an
der Flaggrenze und alle Kandidaten für P durch. Berücksichtigt man
zusätzlich die genaue Lage der letzten Stelle zum Flag, ergeben sich
sogar −3.439 bzw. −3.438. Der Prüfer verwendet die gröbere Grenze.

## Erst die lange, dann die kurze Vordergrundlücke

Der fünfzehnte Timer1 endet spätestens bei −2.986. Frühere A sind bis
−1.720 − 2.321 = **−4.041** abgeschlossen. Beim Treffer bei −2.961
kann daher höchstens ein RX oder TX laufen. Zunächst erlauben wir
163 Takte bis zur freien Vordergrundstelle und zusätzlich einen
ganzen RX. Bis zur ersten Wiederholung von A oder B dürfen beide
je eine der elf möglichen Timer1-Stellen belegen. Es bleiben neun
weitere Dienste. Damit vergehen zusätzlich zu den eigenen Takten
höchstens **163 + 82 + 231 + 691 + 9 × 82 = 1.905**.

Die letzte Stelle einschließlich aller Einschübe liegt dann bis
−2.961 + 434 + 1.905 = −622. Ein zweites A oder B und das nächste O
liegen später. Die letzte TCNT1-Probe liefert höchstens 930 + 1.905
= 2.835. TOP bleibt 3.000 und RETI endet spätestens bei **−14**.
Damit ist der ganze sechzehnte Timer1 vor null untergebracht, ohne
bereits kurze Vordergrundlücken anzunehmen.

Der Prüfer wiederholt die [neun Reglerwege](wait_credit.md) und
bestimmt die größten Lücken zwischen freien Grenzen. Eine Lücke,
die den Anfang des betrachteten Abschnitts schneidet, zählt ganz.

| Letzte eigene Vordergrundtakte bis null | 3.500 | 2.961 | 2.460 | 2.229 | 1.921 |
|---|---:|---:|---:|---:|---:|
| Größte Lücke über alle neun Wege | 31 | 15 | 15 | 5 | 5 |

In den letzten 3.500 Takten der gemeinsamen Uhr liegen mindestens
1.040 eigene Takte von Timer1 und alle 231 Takte des E-Schritts.
Auch bei einem Einschub zählen sie getrennt. Damit bleiben höchstens
2.229 eigene Vordergrundtakte. Ab −2.961 reicht schon der Abzug von
Timer1 allein für die Spalte 1.921. Die fünf Takte gelten also bei
der Auswahl. Es genügt **−2.961 + 82 + 5 = −2.874** als Obergrenze.

## Letzte Öffnung und Zeitbasis

Bis zum B bei −1.280 bleiben höchstens 87 + 231 + 10 × 82 = 1.138
Takte Verzögerung. Selbst die letzte Öffnung mit allen Einschüben
endet bis **−1.389**, also vor B. B kann noch im gesperrten Schluss
fällig werden. Die letzte TCNT1-Probe liegt bis 2.068 und RETI bis
−781. Der nächste Timer1-Treffer bei +40 passt zur Gutschrift 51.017.

Bei gesetzter E-Maske prüft der Lauf für beide OCF0A-Werte die
[Zählerabschnitte](wait_zbound.md) erneut. Die drei Abschnitte
haben je identische Ein- und Ausgänge sowie Vergleichsspuren
zwischen den beiden Varianten. Alle Werte von 0 bis 2.872 ergeben
8.619 Ausführungen je Bild. Hinzu kommen zwölf ganze Aufrufe mit
Verzögerung 0, 87, 1.138, 1.905, dem jeweiligen TOP-Grenzwert und
einem Takt darüber. Die Prüfung umfasst beide Wege unabhängig davon,
welcher bei einer konkreten E- und UART-Folge eintreten kann.

## Wiederholung und Reichweite

Der Prüfer verwendet die [Referenzeingaben](../solo_auto.md#wiederholen)
mit aktiven Assertions und vier Programmarchiven in der Reihenfolge
2995, 1431, 3000, 1436. Die Berichte und 3.094 abgerufenen
Befehlsadressen stimmen überein. SHA-256 der JSON-Zeile mit
Zeilenumbruch ist
`bed9d17ce940f655ccaef7033a6c51a745ff08c132d2fae7573d72c4f4d7ef7c`.

Die Rechnung verbindet Zeitgrenzen vorbereiteter Wege. Der tatsächliche
Druckverlauf und die Erreichbarkeit aller angenommenen Zustände bleiben
offen. `prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
