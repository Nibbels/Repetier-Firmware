# X44 · Der erste TX muss vor den beiden letzten Öffnungen liegen

**Ein TX bei `0xe802` oder `0xe8f6` hat im langen inneren X-Schritt
bereits einen TX im selben Timer1 vor sich.** Die Aussage gilt auf den
vier geprüften X44-Bildern unter den folgenden Bedingungen, auch mit
COMPB und unabhängig von der Phase des Empfangs. Der erste TX entfällt
damit als eigener Fall für beide [direkten Sperren](wait_activewire.md).

## Bedingungen

[Innerer X-Schritt](wait_activepath.md) einschließlich tatsächlicher
X-Flanke und durchgehend gültiger Register, Zeiger und Stapel. Ab dem
ersten Befehl des alten Timer1 gelten die [Betriebsbedingungen](later.md#betriebsbedingungen).
UDRIE0 ist beim Eintritt gesetzt und wird bis zur untersuchten Auswahl
nicht neu gesetzt. Spätestens 640 Takte nach Eintritt ist ein noch
ausstehendes UDRE0 sichtbar und bleibt es bis zum Schreiben von UDR0.
Das entspricht im Modell einem bereits freien Register oder einem
wartenden Byte mit höchstens einer verbleibenden Schiebezeit. Eine
andere Baudrate oder eine angehaltene Leitung braucht eine eigene Grenze.

Bis zur betrachteten Auswahl bleiben der Timer1-Selbstausschluss,
durchgehender PWM-Takt und die autonome E-Uhr mit I = 36 erhalten.
An den letzten 15 offenen Befehlen gelten die warmen Preise für A,
B, Überlauf und RX. Kein weiterer vorrangiger Dienst. Keine Annahme
über ein bestimmtes empfangenes Zielbyte oder den Abschaltgrund.

## Das Zeitfenster reicht auch mit anfangs vollem Empfang

Der [Prüfer](wait_activefirst.py) verbindet für jeden der drei
X-Kontexte zwei kürzeste Wege im verknüpften Graphen. Er zählt ab
dem ersten Befehl des Vektorziels ohne fremde Dienste. Bei identischem
Sprung- und Folgeziel zählt für die Untergrenze der kürzere Weg.

| Auswahl | Bis zur X-Flanke | Ab dem X-Befehl | Insgesamt mindestens | Erste der 15 Öffnungen frühestens |
|---|---|---:|---:|---:|
| `0xe8f6` | 381, 416 oder 421 | 313 | 694 | 670 |
| `0xe802` | 381, 416 oder 421 | 315 | 696 | 672 |

Die 15 unmittelbar vorausgehenden Befehle kosten zusammen höchstens
24 eigene Takte und lassen alle Interrupts zu. Ohne erzwungene X-Flanke
ergeben sich dagegen nur 275 bzw. 277 Takte als Untergrenze. Der
Schluss lässt sich daher nicht auf einen beliebigen Timer1 übertragen.

Wäre TX bisher nie gewählt worden, hätte bei jeder dieser Öffnungen
ein vorrangiger Dienst gewinnen müssen. Bei L Takten Länge lassen wir
je ein altes B- und Überlaufflag und drei alte RX-Bytes zu, zusätzlich
je eine neue Ankunft schon bei Fensterbeginn. Für die Anzahlen gilt

* A höchstens 1 + ⌊L / 2470⌋,
* B höchstens 2 + ⌊L / 4096⌋,
* Überlauf höchstens 2 + ⌊L / 16384⌋,
* RX höchstens 4 + ⌊L / 640⌋.

Bei Preisen 233, 850, 87 und 82 plus 24 eigenen Takten sinkt die
Schranke von 12.774 über 7.732, 4.992, 4.349, 4.034 und 3.184 auf
3.020 Takte. Das erlaubt höchstens 2 + 2 + 2 + 8 = **14 Dienste**.
Ein freier Platz hätte TX ausgewählt. Da der leere Zweig UDRIE0
löscht, muss der frühere TX UDR0 geschrieben haben. Insbesondere
war der Ring beim Eintritt nicht leer. Für die spätere Auswahl darf
der Ring bereits leer sein.

## Nachprüfung

Mit aktiven Assertions und den vier [gebundenen Archiven](wait_activepath.md#nachprüfung)
ab `research/task0032-ports`. Die [Gegenrechnung](wait_activefirst_test.py)
zählt unabhängig alle Dienstanzahlen und prüft auch die Grenze von
14 Öffnungen sowie ein verspätetes UDRE-Angebot.

```sh
python3 -B -m unittest joint.wait_activefirst_test
python3 -B joint/wait_activefirst.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`32d59607965e66d568825996c519c24a192dff99500cc50954c9a6ffbccd7de2`.
8.679 Vektoradressen verglichen. Kein Nachweis der Vorgeschichte ab
Start, keine bedingungslose Kürzung der Paarliste und keine Gerätefreigabe.
