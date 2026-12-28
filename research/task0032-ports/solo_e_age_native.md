# Solo X44 · E-Zeitgrenzen auch für Native #1433

**Die Fristen für die [Grundmenge](solo_e_age.md) und die [letzte E-Flanke](solo_e_age_pulse.md) gelten unter denselben Bedingungen auch für Native #1433.** Der [Prüfer](solo_e_age_native.py) berechnet die dafür nötigen Zeiten aus dem nativen AVR-Programm von `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die frühere Funktionsprobe der beiden Bilder allein enthielt noch keine native Zeitrechnung.

| Teilrechnung in CPU-Takten | Arduino #2997 | Native #1433 |
|---|---:|---:|
| Sichtbares, freigegebenes COMPA-Flag bis Auswahl, mit EEPROM-Zuschlag | 3.963 | 3.963 |
| Auswahlbudget einschließlich Vektor und Freigabe | 4.234 | 4.234 |
| Erste E-Flanke bei passender Richtung | 12.663 | 12.663 |
| Erste E-Flanke mit nötiger Umkehr bei mindestens zwei offenen Schritten | 19.585 | 19.585 |
| Jede Folgeflanke bei fortbestehendem Bedarf in gleicher Richtung | 6.666 | 6.666 |
| Grundmenge einschließlich ECMP bis auf einen Schritt | 26.251 | 26.251 |
| Grundmenge vollständig bei mindestens zwei fehlenden Schritten oder passender Richtung | 32.917 | 32.917 |

Die letzten beiden Zeilen setzen eine fortbestehende Vorwärtsschwelle und eine der zugelassenen ECMP-Dichten voraus. Die Ausnahme für einen einzelnen Gegenschritt bleibt bestehen. Alle bisherigen Einschränkungen gelten weiter, insbesondere I = 36, alter Rest höchstens 40 Ticks, intakte Objekte und Takte, durchgehender Inhaber, normale Timer1-Eintritte, geprüfte IRQ-Quellen sowie keine Sperre, Abschaltung oder Rücknahme der Freigabe vor Auswahl.

## Was neu geprüft wurde

- Die [IRQ-Prüfung](solo_irq_preserve.md) vergleicht hier zusätzlich die Kanten je Aufrufkontext. Die 8.670 erreichten Befehlsadressen sind bytegleich. Bei den [Vordergrundpfaden](solo_native_stack.md) stimmen nach Auflösen der Sprungstummel die lokalen Kanten, Aufrufziele und alle 269 geordneten Tabellenziele überein.
- Das native Archiv enthält keine Kopie der Sketch-Quellen. Der Prüfer liest dafür die 200 Dateien des sauberen Checkouts und vergleicht sie mit dem Arduino-Archiv nach Berücksichtigung der generierten Zeilen. ELF, HEX, Listing, Symbole und Verifikation stammen jeweils aus dem geprüften Archiv. Für Native werden die IRQ-Berichte für sieben verschiedene Einstiege, die Timer1-Zulassung und der vollständige Vordergrundbericht mit 680 Kontexten und 107.545 Zuständen neu berechnet. Sie stimmen mit den entsprechenden Arduino-Berichten überein.
- Die Timerprüfung kontrolliert die Uhren, das Maskenbyte, die Vergleichsziele und die Freigabe. Die 115 direkten Systemschreibstellen stimmen samt Inhabern überein. Unter 4.778 indirekten Schreibstellen werden die zwei E-Saldozugriffe mit ihrer tatsächlichen Z-Adresse geprüft. Gültige Zeiger und Indizes bleiben Voraussetzung. Vier Gegenproben ändern in privaten Kopien je eine der beiden Ablagen, das Setzen von OCIE0A oder den Bericht über das I-Bit bei der Rückkehr.
- Aus dem nativen Timer1-Graphen mit 38.254 Zuständen folgen erneut 986 und 1.040 Takte für ganze Slots sowie 437 und 649 für die maßgeblichen Teilstücke. Damit gelten die Mindestabstände von 7.272 und 13.512 Takten zwischen Grundbuchungen auch hier. Die Dienstrechnung verwendet 1.002 Takte für die Vordergrundsperre, einschließlich desselben EEPROM-Zuschlags wie bei Arduino.

## Wiederholung

Mit Python ab 3.11, NetworkX 3.4.2, aktiven Assertions, sauberem Checkout und den beiden [vollständigen CI-Archiven](solo_irq_preserve.md).

```sh
python3 -B "$R/solo_e_age_native.py" "$CURRENT" 2997.zip 1433.zip
```

Der Nachweis gilt für die E-Nachführung des RF2000-X44. Keine Hardwareprüfung oder Änderung der Freigabekriterien. `releaseProof=False`.
