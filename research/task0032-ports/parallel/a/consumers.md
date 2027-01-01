# H4 · Welche 0044-Tests das Solo-Programm ausführen

[consumers.py](consumers.py) prüft den sauberen Git-Stand
[c48c392c](https://github.com/Nibbels/Repetier-Firmware/tree/c48c392c0f0d8cd2fa074e57079126c48d5ed70c),
[Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/artifacts/18094033428)
und [Native #1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/artifacts/18094805850)
in dieser Argumentreihenfolge mit Python 3.12 und aktiven Assertions.
Die ZIP-, ELF- und HEX-Prüfsummen für X44 stimmen. Die folgenden
Befunde stammen aus den CI-Aufrufen und ihren Protokollen.

**Eine von vierzehn nativen 0044-Proben betrifft X44.** Die
[Fallliste](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0044/run-linked.py)
und alle Kennungen im Archiv stimmen mit dem jeweiligen Board,
Commit und ELF überein. Vier Proben prüfen den Lookahead je eines
Boards. Die zehn weiteren Proben einschließlich der beiden Diagonalen,
der Nachschubpause und HeatWait verwenden RF1000. Im X44-Protokoll
stehen zwei geschützte Zählerabfragen und acht Profile mit jeweils
80 gemessenen Erweiterungen und 80 unveränderten Wiederholungen.
Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0044/task0044-linked.py)
vergleicht den vollständigen Ring mit der unabhängig berechneten
Energiegrenze. Er ruft die Erweiterung isoliert auf.

| Frühere Eingabe | Erhaltene Gegenprobe in #3000 |
|---|---|
| #284 | Zurückgewiesener Kaltstart, erneute Freigabeprüfung und 16 kompilierte Negativkontrollen |
| #290 und #293 | 24 Rampenpfade, 26.186 Slots, 63 Übergänge, neun Wiederanläufe sowie im separaten X44-Hosttest 56 Bremsanforderungen |
| #291 | 1.440 gemeinsame Projektionen und fünf Grenzfälle |
| #292 | Zweimal 32 ADC-Fälle direkt nach dem Verbrauchen einer Freigabe |
| #294 | ADS-Statusbit bei +43, +51 und +146 Takten, beide Reihenfolgen mit den jeweiligen TX-Kollisionen |

**Entscheidung.** Die 24er-Kontrolle bleibt wie 32 und 48 eine
temporäre Änderung im Hosttest. Er bestätigt für 40 Plätze 9.768
Bremsfälle. Die 45°-Hostfolge ohne Nachschubregelung meldet bei
L0/L20/L30 jeweils 0/2/18 E-Rückpulse. Die gesteuerte RF1000-Folge
mit 1.000 Befehlen und L30 meldet 529 vorwärts und 17 rückwärts,
netto 512. Sie erfüllt die CI-Grenze 18 und überschreitet die frühere
Siebenerkontrolle. Diese Fälle bleiben ebenso getrennt erhalten wie
die [frühere vollständige ADS-Veröffentlichung](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/solo_mesh_publish.md)
mit abweichender Vorgeschichte. Keine Aussonderung, keine Übertragung
der RF1000-Zeiten auf X44.

Unterhalb der ZIP-Prüfung fallen vier Änderungen auf. Sie betreffen
eine falsche Boardkennung, geänderte Pulssummen bei gleichem Netto,
eine fehlende Ringprüfung und einen fehlenden ADC-Fall.
