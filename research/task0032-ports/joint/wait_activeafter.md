# X44 · Wiederholter Empfang nach dem Transportstopp

**Nach der ersten Empfangslücke reicht auf dem Rückweg bis zum RET
bei `0x2786e` die tatsächlich vorgefundene Folge von Sperren.**
Die längste Sperre kostet 119 Takte. Innerhalb von sieben Öffnungen
kann nur eine solche Sperre liegen. Für spätere Fenster genügt dieselbe
Rechnung, wenn die folgenden Bedingungen weiter gelten.

## Übergabe und Geltung

Arduino #2995, voller [Transportstopp](wait_activelease.md) bei
`0xe802 × 0x27812` mit dessen Betriebsbedingungen. Die Übergabe erfolgt
am RX-RETI mit leerem Hardwareempfänger, spätestens 2.475 Takte nach
der ursprünglichen TX-Auswahl. COMPB und Timer0-Überlauf waren vor
1.532 ausgeschlossen. Ein noch unbehandeltes Flag kann daher bis
zu 943 Takte alt sein. Dieses Alter bleibt im ersten Fenster enthalten.

Für die anschließende Zeit gelten folgende Voraussetzungen.

* Die CPU ist wach. Vektorprioritäten, Sichtbarkeit der Flags, Stack,
  Register, Objektgrenzen und die [Dienstpreise](wait_activewire.md)
  gelten durchgehend. RX bleibt freigegeben, jedes sichtbare Byte
  wartet bis zur UDR-Lesung. Zwischen Byteenden liegen mindestens
  640 Takte. RX kostet höchstens 82, davon 33 bis zur Lesung.
  Der niedriger priorisierte TX darf an jeder freien Öffnung bis
  zu 84 Takte kosten.
* Beide Tastgrade und TIMSK3-Bits bleiben null, ebenso OCIE0A.
  Kein weiterer Dienst oder Neustart. Das Terminalbyte bleibt im
  Bereich 1 bis 6. Der [Terminal-Timer1](wait_terminal.md) darf,
  falls noch ausstehend, einmal mit 149 Takten eintreten. Danach
  bleibt OCIE1A aus.
* B bezeichnet COMPB mit höchstens 740 Takten, O den Überlauf
  mit höchstens 85. Die Abstände der Flagsetzungen betragen mindestens
  4.096 bzw. 16.384. Für die günstigeren Zeilen gilt zusätzlich das
  [normale PWM-Raster](../solo_tx_grid.md) mit den vier COMPB-Preisen
  654, 740, 723, 723 bei abgeschalteten Heizkanälen. Alle zugehörigen
  Filter müssen auch an späteren Diensten gelten.

## Welche Vordergrundzeiten reichen?

Eine Öffnung ist eine Stelle, an der alle betrachteten Interrupts
zugelassen sind. Ein Intervall zählt die eigenen Vordergrundtakte
bis zur nächsten Öffnung, einschließlich des Pflichtbefehls nach RETI
und möglicher Sperren. Es genügt **entweder** ein Höchstwert H je
Intervall **oder** für jedes Präfix der Länge n insgesamt höchstens
`5n + Z` eigene Takte. Z darf innerhalb des Präfixes beliebig verteilt
sein. Die Zeile wird zu Fensterbeginn gewählt und bleibt bis zur
nächsten freien Öffnung gültig.

| Preisansatz | Timer1 | H | Erste Lesung mit H bis | Freie Öffnung mit H bis | Z | n bis |
|---|---|---:|---:|---:|---:|---:|
| B und O getrennt | möglich | 47 | 1.279 | 1.633 | 168 | 7 |
| B und O getrennt | aus | 112 | 1.278 | 1.827 | 322 | 6 |
| PWM-Raster | möglich | 68 | 1.277 | 1.694 | 254 | 7 |
| PWM-Raster | aus | 141 | 1.279 | 1.915 | 408 | 6 |

Bei den vier Summengrenzen liegen die Lesungen bis 1.279, 1.366
und 1.453, die freie Öffnung bis 1.507. Zeiten ab jeweiligem
Fensterbeginn. Ein zusätzlicher Takt bei H bzw. Z verletzt jeweils
die konservative Schranke für die erste Lesung.

## Warum das nächste Fenster wieder mit leerem RX startet

Das erste Fenster beginnt bei der Übergabe. Danach beginnt ein neues
Fenster an jeder Öffnung ohne bereitstehenden RX, B, O oder Timer1.
Dort kann TX gewinnen. Der [Prüfer](wait_activeafter.py) berechnet
vorsorglich auch am Anfang des ersten Fensters einen TX. Innerhalb
des Fensters gibt es keinen weiteren TX, da er schon den nächsten
Fensterbeginn markieren würde.

Nach b, o und t bisherigen B-, O- und Timer1-Diensten sowie r RX
sind bis zur nächsten Öffnung `n = 1 + b + o + t + r` Intervalle
vergangen. Die Zeit besteht aus höchstens 84, der Vordergrundgrenze
für n und den bereits angefallenen Diensten. Der Prüfer zählt
b, o, t jeweils bis eins und r bis drei. Das ist induktiv ausreichend.

* Mit den bislang gültigen Preisen liegt die nächste Öffnung bei
  höchstens 1.915. Selbst 943 + 1.915 liegt unter 4.032. Somit ist
  kein zweites B- oder O-Flag möglich. Wenn beide auftreten, kann
  im normalen Raster B nur 64 Takte nach O fällig sein. Die engste
  andere Lage hätte 4.032 Takte Abstand. Über alle 16.384 Phasen
  bleibt somit für beide zusammen 654 + 85 = 739. Bei B allein
  bleiben 740 angesetzt.
* Für r kleiner drei liegt die Öffnung plus 33 strikt vor
  `(r + 2) × 640`. Ein hier gewählter RX liest somit vor dem
  übernächsten Byteende. Gewinnt ein anderer Dienst, wird das
  verlängerte Präfix erneut geprüft. Nach drei RX liegt selbst
  die späteste Öffnung noch vor dem vierten Byte bei 1.920.
  Spätestens nach Ausschöpfung der übrigen Dienste ist sie frei.

Ab dieser Öffnung ist auch kein älteres B oder O mehr anhängig.
Die 943 Takte Reserve können in jeder Wiederholung stehen bleiben.

## Prüfung des verknüpften Rückwegs

Der Weg ab `0x27846` umfasst einschließlich der Helfer 383 Adressen.
Beide Aufrufe zum Löschen des Sollwerts übergeben Tastgrad null.
An `0xdbd8` und `0xdbfa` führen die weiterhin gelöschten Anforderungen
an den Fristtests vorbei. Der Prüfer findet nur die CLI bei `0x2b010`
und `0xe40c`. Mit dem Befehl nach dem Wiederherstellen von SREG
kosten sie bis zu 36 und 119 Takte. Danach folgen jeweils mindestens
sechs weitere offene Intervalle ohne Sperre. Alle übrigen Intervalle
kosten höchstens fünf Takte. Auch die zweite Wiederherstellung aus
r28 bei `0x27868` mit nachfolgendem POP passt darin.

Damit genügen `5n + 114`. Für vollständig hier liegende Fenster
reichen selbst bei getrennten Preisen und möglichem Timer1 für die
Lesungen 1.225, 1.312 und 1.399, für die freie Öffnung 1.453 Takte.
**Fenster über den RET hinaus sind noch zu prüfen.** Die wiederholbare
Aussage betrifft das rechtzeitige Lesen von UDR. Freier Platz im
Software-Ring, intakte Pakete und die Vorgeschichte bleiben offen.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und den [unveränderten Eingaben](wait_activecut.md#nachprüfung).

```sh
python3 -B -m unittest joint.wait_activeafter_test joint.wait_activelease_test joint.wait_activewire_test
python3 -B joint/wait_activeafter.py "$W/source" "$W/2995.zip" | sha256sum
```

SHA-256 der Ausgabezeile einschließlich `WAIT_ACTIVEAFTER` und LF
`34390dadd058fe82e0f98bd6ff78672404001f9b24b480c29fed0a2c06ee64f1`.
Die [Gegenrechnung](wait_activeafter_test.py) permutiert die Dienste,
zählt die Timerphasen vorwärts und prüft die benachbarten Grenztakte.
Der verknüpfte Lauf verwirft vier geänderte Operanden. Keine
bedingungslose Kürzung der Paarliste und keine Hardwarefreigabe.
