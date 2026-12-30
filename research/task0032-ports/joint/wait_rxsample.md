# X44 · Welche ADC-Werte die Veröffentlichung bei B25472 erreichen

**Im ruhigen Profil auf Arduino #2995 kostet B25472 höchstens 489
Takte.** Die neun Wandlungsergebnisse nach dem [Schnitt bei −12](wait_rxphase.md)
dürfen unabhängig voneinander zwischen 0 und 1.023 liegen. Bei
sonst gleichen Eingaben führen sie über denselben Zweig. Der
veröffentlichte Wert von Kanal 0 wird bis zur letzten UDR-Frist
bei +41.599 unter den folgenden Bedingungen nicht ausgewertet.

Zeit null ist das erste Byteende des zweiten ASCII-Blocks nach G28.
Es gelten der gebundene Vorlauf, die [Raster- und ADC-Bedingungen](wait_rxpoll.md),
die [Bedingungen für COMPB](wait_rxpublish.md), der
[ausbleibende Temperaturtick](wait_rxtick.md) und der
[Vordergrund ohne Bedienaktionen](wait_rxgrant.md). Gültige Objekte,
Register, Stack und Zeiger sowie exklusive Zugriffe auf die ADC-Felder
sind vorausgesetzt. Wie bei der [Zwischensumme](wait_rxsum.md) ändern
die Zahlenwerte im Modell weder Wandlungsdauer noch Bereit-Flag.

## Die neun neuen Proben

Beim Instruktionsrand 114.638.884 vor Bedienung des Flags bei −12
enthält der gebundene Speicher ab `0x04cc` die Bytes
`00 17 9d 09`. Kanal 0 hat 23 Proben mit Summe 2.461. Der Nachweis
benötigt nur diese Summe. Die einzelnen älteren Proben dürfen sich
unterschieden haben.

B25464 bis B25471 bilden die Zwischensumme. Die neunte neue Probe
bei B25472 ab +36.241 vervollständigt den Block. Selbst die größte
mögliche Summe 2.461 + 9 × 1.023 = 11.668 passt in 16 Bit. Bei
`0xe046` lädt der Code den Schleifenzähler 3. Dreimaliges
Rechtsschieben ergibt damit einen Rohwert von **307 bis 1.458**.

Bei `0xe068` kopiert die Firmware den Rohwert aus r14 und r15,
subtrahiert eins und vergleicht vorzeichenlos mit 4.091. Für jeden
erreichbaren Wert ist der Sprung bei `0xe072` nach `0xe07a` genommen.
Er kostet zwei Takte. Der andere Zweig würde einen Takt für den
Sprungversuch und fünf für `LD`, `ANDI` und `ST` benötigen. Der
[Prüfer](wait_rxsample.py) trennt im vollständigen COMPB-Graphen
mit 17.013 Zuständen beide Zweige bis RETI.

| Profil bei B25472 | Erreichbarer Zweig | Gegenprobe außerhalb des gültigen Bereichs |
|---|---:|---:|
| Ruhende Tasten und keine X24-Anforderung | 489 | 493 |
| Allgemeine COMPB-Rechnung | 525 | 529 |

Die Grenzen schließen acht Takte Eintritt und fünf Takte RETI ein.
Andere Eingaben wie die Heizungsuhr dürfen den übrigen Weg weiterhin
verändern. Insbesondere sind 489 Takte eine Obergrenze.

## Wo das Ergebnis bleibt

Die beiden folgenden `LDD` und `MOVW` werten keine Statusbits aus.
Das `ADD` bei `0xe080` ersetzt die vom Vergleich abhängigen Flags.
Die Werte in r14 und r15 werden bis zum ADC-Neustart nur für den
Vergleich und die beiden Speicherbefehle bei `0xe0d2` und `0xe0d4`
benutzt. Das prüft der Graph ab Ende der Schiebeschleife über 150
Zustände. Für den Rückweg ab `0xe138` gilt die
[Registerprüfung](wait_rxsum.md). Summe und Probenzähler werden
gelöscht. B25473 bei +40.337 ist die erste Probe der nächsten Serie.
Sie kann vor +41.599 keine weitere Veröffentlichung auslösen.

Der Prüfer bindet die 200 Quelldateien und die Adressbildung im
verknüpften Programm. Das Feld `temperatureAdcValues` beginnt bei
`0x0880`. Nach der Initialisierung schreibt nur COMPB die neuen
Werte. Es gibt keinen direkten Zugriff auf `0x0880` oder `0x0881`.
Bei den indirekten Lesern sind zwei Fälle zu unterscheiden.

* `0x1f420` bereitet den Zugriff bei `0x1f434` vor. Auch der Aufruf
  bei `0x1f580` liegt in `sampleForControl`. Ohne Temperaturtick und
  Bedienaktion ist keiner der vier Aufrufer dieser Funktion im breiten
  Vordergrund mit 72.298 erreichbaren Adressen enthalten.
* Der Aufruf von `0xdd54` bei `0x8eba` bleibt zulässig.
  Sein einziger Vorgänger `0x8eb8` setzt r24 auf **2**. Ab
  `0xdd5a` verdoppelt der Code den Index und addiert `0x0880`.
  Die beiden Lesungen greifen auf `0x0884` und `0x0885` zu.
  Der andere Aufrufer bei `0x1f580` entfällt wie oben.

Als Gegenprüfung führt der Prüfer bei fester gültiger Heizungsuhr
alle 9.208 Summen von `0xe022` bis vor `0xe142` aus. Alle benötigen
auf diesem Testweg 251 Takte mit derselben Befehlsfolge. An den
beiden Bereichsgrenzen kosten die Summen 7 und 32.736 jeweils 255
Takte, die Summen 8 und 32.735 jeweils 251. Die 1.024 möglichen
ersten Proben im Folgeblock benötigen jeweils 30 Takte und lassen
die Veröffentlichung von Kanal 0 bestehen.

## Wiederholung

Wie bei [wait_rxphase](wait_rxphase.md) mit aktiven Assertions.
`FIRMWARE` enthält den Unterordner `Repetier`. Für den Schnitt genügt
entweder das bereits vorhandene 8.704-Byte-Speicherbild unmittelbar
vor der Timer1-Auswahl oder eine erneute Beobachtung desselben
Vorlaufs. Beide Modi prüfen dessen vollständige Speicherkennung.

```sh
python3 -B joint/wait_rxsample.py cut "$CUT" | sha256sum
python3 -B joint/wait_rxsample.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxsample_test
python3 -B joint/wait_rxsample.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeilen mit LF

* Schnitt `2735a38b8c44a5966eb6c7d60b5c66c2d56c0066470b463e6e0150116155af4a`
* Rechnung `96f6fd2dabdd2821de259f1e348f08c01d1ddfc3902bee443fdd9ee07d073d64`

Die [Tests](wait_rxsample_test.py) prüfen Bereich, Speicherbindung
und Beobachtung des Schnitts. Keine allgemeine Aussage über die
Temperaturregelung, keine Hardwarefreigabe.
