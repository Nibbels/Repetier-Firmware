# X44 · Erste mögliche Verspätung nach G28

**Beim zweiten wartenden Byte bleibt nur noch Zeichen 58 offen.**
Bei der ersten Lesung eines zusammenhängenden Rückstands sind es
14 Positionen. Das gilt im engeren Zeitmodell des zweiten ASCII-Blocks
von Arduino #2995. Keine der [simulierten Fahrten](wait_rxreview.md)
zeigte an diesen Stellen einen Empfangsverlust.

| Lage in der wartenden Folge | Noch zu prüfen, ab dem M von M104 als Zeichen 1 |
|---|---|
| Erste Lesung | 31, 32, 37, 38, 43, 44, 45, 50, 51, 56, 57, 58, 63, 64 |
| Zweite Lesung | 58 |
| Ab der dritten Lesung | Keine erste Verspätung unter diesen Voraussetzungen |

Der Rückstand setzt sich fort, wenn das nächste Byte schon beim
Lesen des vorigen fällig ist. Die beiden Zeilen zu Zeichen 58
beschreiben also unterschiedliche Anfänge. Auch bei einer weiter
leeren Queue für die Timer1-Entscheidungen 6 bis 10 bleiben neun
Positionen der ersten Zeile. Dafür müsste man den Zeitpunkt der
ersten Queue-Veröffentlichung noch nachweisen.

## Fünf Nachweise zum selben Zeitfenster

1. Die [Timer1- und Warmup-Rechnung](wait_rxarm.md) liefert 15 und
   drei offene Positionen bei beliebiger regulärer Veröffentlichung
   nach dem ersten G1-LF. Der dritte Z-Impuls liegt im gebundenen
   Präfix. Bei der vierten Flanke bleibt der konkrete Zeitpunkt offen.
2. Die [Temperaturuhr](wait_rxtick.md) hat bis zur Hostfreigabe
   65 Temperaturticks veröffentlicht und alle 65 sind verbraucht.
   Der Zähler erreicht danach bis LF plus 1.279 höchstens 296 von 391.
3. Der [Kontrollfluss der Heizfreigabe](wait_rxgrant.md) lässt dann
   ab dem äußeren Schleifenkopf keinen positiven Aufruf bei
   `0xe438` zu. Das schließt auch einen vorher begonnenen und beim
   ersten Byteende noch laufenden Aufruf aus.
4. Bei der [einzigen ADC-Veröffentlichung](wait_rxadc.md) betragen
   die Obergrenzen für die zweiten Bytes 57 und 59 jeweils 1.279
   und 1.278 Takte. Für die 58 muss bei Ende des vorigen Bytes
   bereits Timer1 mit einem Restauftrag laufen. Die Zeitprüfung
   der Z-Korrektur muss bestanden sein und drei Öffnungen müssen
   durch Timer0-Überlauf, COMPB und RX belegt sein. Eine fällige
   Korrektur kann noch durch den Endschalter verhindert werden.
5. Mit [leerem aktivem Zeiger beim Druckschutz](wait_rxnull.md)
   kostet der Vordergrund für die ersten zwei Öffnungen höchstens
   284 und 286 Takte. Position 12 als erstes wartendes Byte erreicht
   höchstens 1.279 Takte. Beide Druckentscheidungen bleiben erlaubt.

Das nächste Ziel ist die gemeinsame Erreichbarkeit der drei Bedingungen
bei Zeichen 58. Die maximale Laufzeit einer isolierten Timer1-Fortsetzung
reicht für die Entscheidung nicht aus. Die Rechnung verlangt das
[engere Profil](wait_rxbusy.md) einschließlich ruhender Eingänge,
der geprüften Timerzustände und der festen Bytephase. Die zulässige Zeit bis zur UDR-Lesung
beträgt höchstens 1.279 Takte. Schon ein zusätzlicher Takt würde die
engsten Rechnungen öffnen. Andere Zeitlagen, geänderte Bedienung und
ein realer Repetier-Server brauchen eigene Nachweise.

## Wiederholung

Der [Prüfer](wait_rxseal.py) führt alle fünf Prüfungen erneut aus und
bindet deren Ergebniszeilen. Zusätzlich gelten die Eingangskontrollen
der [gemeinsamen Empfangsprüfung](wait_rxreview.md). Ab
`research/task0032-ports`, Python 3.12 mit aktiven Assertions,
NetworkX 3.4.2, Quellstand `1b16d032`, RUN mit den vier
`pause-*.json` und EXTRA mit den zugehörigen Timer5-Protokollen.

```sh
python3 -B -m unittest joint.wait_rxseal_test
python3 -B joint/wait_rxseal.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" "$EXTRA" --jobs 3 | sha256sum
```

Die [Tests](wait_rxseal_test.py) prüfen fehlende oder veränderte
Berichte und den Umfang der Aussagen. SHA-256 der gemeinsamen
Ergebniszeile einschließlich Kennung und LF
`3f26d867bf4540a3825ac55914dec7e9be0689e46a43bb6cff51511b5c804a93`.
Keine Freigabe für einen Hardwareversuch.
