# X44 · Lesefristen bis zum letzten Paket vor B29325

**Auf Arduino #2995 sind unter den geprüften Voraussetzungen
2.024 V2-Bytes je Referenzfahrt bis Ende N106 abgedeckt.**
Die neun neuen Pakete tragen 198 Bytes bei. Der [Prüfer](wait_rxmorespan.py)
verbindet die [vorigen Grenzen](wait_rxrepeatspan.md), die
[Eintrittszustände](wait_rxmorecut.md), die [Schritte mit 7.673
Schritten pro Sekunde](wait_rxmorex.md), den [Vordergrund](wait_rxhighfg.md)
und den [Timer0-Kalender](wait_rxhighgrid.md). In N102 und N106
benötigt er zusätzlich je einen [beobachteten leeren Empfangspuffer](wait_rxsplitempty.md)
innerhalb des Pakets. Alle vier Pausenläufe haben hier dieselbe
Vorgeschichte.

| RX | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter | Erster ausgeschlossener X-Schritt |
|---|---:|---:|---:|---:|---:|
| N98 | 1250 | 1508 | 1647 | 290 | 2887 |
| N99 | 1238 | 1485 | 1569 | 519 | 2922 |
| N100 | 1238 | 1485 | 1569 | 204 | 2957 |
| N101 | 1025 | 1283 | 1422 | 446 | 2989 |
| N102 | 1250 | 1710 | 1794 | 728 | 3025 |
| N103 | 1025 | 1283 | 1422 | 375 | 3058 |
| N104 | 1159 | 1417 | 1556 | 652 | 3094 |
| N105 | 1025 | 1283 | 1422 | 280 | 3127 |
| N106 | 1159 | 1571 | 1710 | 646 | 3161 |

Alle drei Grenzen zählen ab dem ersten Byteende der jeweiligen
Wartefolge. Es gelten 1.279, 1.919 und 1.919 Takte. Das Bytealter
in den Spuren zählt jeweils ab dem eigenen Byteende. In N102,
N104 und N106 wartet bei genau einer Lesung schon das folgende
Byte. Der [Ausschluss der teuren Dreifachverdrängung](wait_rxleveltail.md)
gilt für B29144 und B29168 mit dem unmittelbar vorangehenden B
zu je 339 Takten. Die [Tests](wait_rxmorespan_test.py) prüfen auch
die Grenzlagen der beiden folgenden Rechnungen.

## N102 mit noch offener Abschaltung

Die Zeiten zählen hier ab dem ersten Byteende von N102. Die
ersten sechs Bytes werden als eigener Block gerechnet. Ab
+3.513 ist der Puffer leer. Das nächste Timer1-Flag steht bei
+4.764, OFF bei +4.878, O7933 bei +4.942 und B29216 bei +5.006.
Die verbleibenden Schritte enthalten keine neue E-Buchung.

* Für eine erste Lesung ab +3.840 oder +4.480 reichen bis zur
  Auswahl 84 + 170 + 6 = 260 Takte. Selbst +4.740 liegt vor
  dem nächsten Timer1. Bis UDR0 kommen 33 Takte hinzu.
* OFF ist spätestens bei +4.878 + 1.050 + 145 = +6.073 beendet.
  Nur bei +5.120 und +5.760 kann es noch zur ersten Lesung
  beitragen. Dann läuft die Wartezeit schon ab +4.878. Die
  späteste Auswahl liegt bei +7.006, vor dem zweiten Timer1
  ab +7.418. Der Preis mit nur einem Timer1, OFF und beiden
  anderen Vektoren zählt dann ab dem früheren Flag.
* Ohne OFF genügen selbst mit altem und neuem Timer1
  84 + 558 + 575 + 33 = 1.250 Takte. Die Folgezugriffe
  erlauben durchgehend beide Timer1, OFF und das volle Paar.

## N106 mit 638 Takten für ADC und Überlauf

Zeitnull ist jetzt das erste Byteende von N106. Nach zwölf Bytes
ist bei +7.404 der Empfangspuffer leer. OFF ist beendet und bis
zur Frist ist keine weitere Buchung möglich. O7957 bei +8.798
und B29312 bei +8.862 kosten 80 und 558 Takte. Für die späteste
Rückkehr bleibt der Überlauf vorsorglich mit 85 angesetzt.

1. B endet spätestens bei +8.862 + 85 + 555 + 558 = +10.060,
   O spätestens bei +8.798 + 84 + 557 + 558 + 85 = +10.082.
   Das letzte betroffene Byteende liegt daher bei +9.600.
2. Die Auswahl bis +10.846 liegt vor dem zweiten Timer1 ab
   +8.776 + 2.654 = +11.430. Mit dem Paar braucht die erste
   Lesung höchstens 84 + 388 + 638 + 33 = 1.143 Takte.
   Ab +10.240 darf der zweite Timer1 wieder mitwirken. Von
   Timer0 verbleibt nur B29313 mit höchstens 379 Takten.
3. Der erste Block bestimmt mit 1.159 Takten die Gesamtgrenze
   der ersten Lesung. Bei den Folgelesungen genügen die breiten
   Kosten für beide Timer1, auch zusammen mit dem ADC-Paar.

## Nächste Grenze

Ab C = 120.474.342 endet N106 bei +9.934.012. B29325 steht bei
+9.982.682 an. In allen vier Spuren fällt die X3201-Flanke bei
+10.053.327 in den Timer1-Aufruf von +10.052.737 bis +10.057.563.
Das erste Byte von N107 endet 143 Takte nach dieser Flanke.
Der Prüfer bestätigt die Zeiten als Beobachtung. Die neue
Temperaturverwaltung, die Austrittsenergie von N74 und die
Lesefrist von N107 bleiben offen. Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions und allen Ergebniszeilen samt LF. MORECUT
und SPLITEMPTY können [denselben Simulationslauf](wait_rxsplitempty.md)
verwenden.

```sh
python3 -B -m unittest joint.wait_rxmorespan_test joint.wait_rxsplitempty_test
python3 -B joint/wait_rxmorespan.py "$RUN" "$REPEATSPAN" "$MORECUT" \
  "$SPLITEMPTY" "$HIGHFG" "$HIGHGRID" "$MOREX" | sha256sum
```

SHA-256 von `WAIT_RXMORESPAN` mit LF
`5a7e221d24ebf442453dc0d08a8a4271f8dd922aaabac8fbbe1e822a815b84d3`.
