# Task0032 und Task0039 · Verwendungen und Regressionen auf #2997 und #1433

**Alle vier übernommenen Testgruppen liefern nach erneuter Ausführung die vollständigen Hostprotokolle aus #2997 bytegenau.** Der [Prüfer](solo_build_consumers.py) vergleicht 852 ausgewählte Eingabedateien in zwei sauberen Git-Arbeitsverzeichnissen. Innerhalb dieser Auswahl haben sich zwischen `1b16d032` und `22defc36` zwei Dateien geändert.

- `tools/task0032/advance-potential-replay.py` prüft vier weitere Verschachtelungen mit wiederholtem gebrochenem E-Vorhalt. Der vollständige Nachlauf stimmt mit dem CI-Protokoll überein.
- `tools/task0032/current-direct-energy-cases.inc` ergänzt die Bremsfälle. Die erzeugten Quellen, das Gesamtprotokoll und die vier Boardprotokolle stimmen mit den archivierten Dateien überein. Das X44-Protokoll enthält 56 Bremsanforderungen.

## Übernommene Fälle

Die vier [bereits integrierten Gruppen](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/coordination/tasks/Task0032-stack-resume.md#übernommene-regressionen) laufen unabhängig voneinander auf dem neueren Quellstand. Neben dem gesamten Protokoll verlangt der Prüfer jeweils einen konkreten Befund.

| Test | Erneut bestätigt |
|---|---|
| task0044-grid | 24 Rampenpfade, 26.186 Slots, 63 Übergänge, neun Wiederanläufe |
| task0032-queue-junction | 1.440 gemeinsame Projektionen und fünf Grenzfälle |
| heater-lease-integrated | Je 32 ADC-Fälle mit zwei und drei Heizkanälen |
| task0032-twi-peripheral | Erstes ADS-Statusbit bei +43, +51 und +146 Takten, beide Reihenfolgen und die jeweilige TX-Kollision |

Die TWI-Probe deckt die Statusabfrage ab. Der Vergleich der vollständigen historischen Mesh-Veröffentlichung bleibt offen. Auf die früheren Fehlerproben verweist die Tabelle im verlinkten Bericht.

## Beide Bauwege

Der [bisherige Paarvergleich](solo_consumer_pair.md) liefert die Prüfungen für 254 Python-Testeinstiege und drei Workflows. Von den 512 Abhängigkeitsdateien stammen 308 aus Arduino und 204 aus Native. Für die 51 gemeinsamen X44-Einheiten stimmen alle 3.669 geordneten lokalen Einträge der 196 verschiedenen Dateien überein. Die Hostprotokolle gehören zu Arduino. Aus den Dateilisten allein folgt keine Ausführung aller Zweige.

`Motion.cpp` bleibt im geprüften X44-Programm der einzige Verwender von `Repetier/FastRoot98.h`. Die [Hostabhängigkeiten](consumer_scope.md) einschließlich der historischen Wurzelreferenz sowie `PreparedStepCadence.h` und `RampArithmetic.h` bleiben erhalten. Die beiden Task0039-Proben ohne Textausgabe wurden mit einer Uhr-, 32 GPIO- und einer Startübersetzung wiederholt.

Die [beiden X44-Programme](solo_build_print.md) liefern für alle 3.437 verschiedenen Dezimaleingaben identische Messwerte. Die 191 historischen Einzelzeiten stimmen mit dem Bericht von #2997 überein. Beobachtet wurden höchstens 984 Takte und 13 Byte Stack einschließlich Rücksprungadresse bei den Einzelaufrufen ohne Interrupts. Daraus folgt keine allgemeine Zeitgrenze. Kein historischer Prüfer wird ausgemustert.

## Wiederholung

`R` bezeichnet dieses Verzeichnis. Die Arbeitsverzeichnisse enthalten die unveränderten Git-Stände `1b16d0320fe91624862b47eaf07987b5c74c0f00` und `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Der Prüfer verifiziert beide CI-Archive vor den Nachläufen. Verwendet wurden Linux, CPython 3.12 mit aktiven Assertions, NetworkX 3.4.2 und GNU C++ mit vertrauenswürdigen Projektquellen.

```sh
export PYTHONPATH="$R:$CURRENT/research/task0044-lookahead${PYTHONPATH:+:$PYTHONPATH}"
python3 -B "$R/solo_build_consumers.py" "$OLD_TREE" "$CURRENT" 2997.zip 1433.zip
```

Der Abgleich gilt für diese Stände. Bei geändertem Programm bleiben die gemeinsame Zeitprüfung und die Abnahme des neuen Bildes erforderlich. `releaseProof=False`.
