# X44 · Zwei aufeinanderfolgende Z-Aufrufe während einer Hotend-Erneuerung

**Eine ältere Timer1-Ausführung kann die im [kurzen
Vorlauf](wait_phase.md) ausgeschlossene Sendephase herstellen.**
Das gilt für einen vorbereiteten Einstieg mitten im Regler. Der
[Prüfer](wait_prior.py) lässt ab dort durchgehend dieselbe CPU mit
einem Stack, einer Empfangseinheit und beiden Ringen laufen. Die
Zeitpunkte der einzelnen Dienste ab dem Einstieg folgen aus der
Ausführung. Dazwischen werden keine Register, Pulsaufträge oder
Sendepuffer neu vorbereitet.

## Ausgangspunkt

Takt null ist der Eintritt in die Heizfunktion. Der
[Regler](wait_credit.md) mit einem aktiven Hotend, Ziel 210 °C,
vorbereitetem früherem Tastgrad 91 und ohne gültige PID-Historie
liefert 250. Nach 5.051 eigenen Takten bei `0x3ba38` bleiben 706
eigene Takte bis zum Funktionsaufruf. Hier beginnt bei −3.090 die
gemeinsame Uhr. Der vorab ausgeführte Regler dient nur dazu,
Arbeitsregister, Stack und reservierte Probe zu erhalten.

* CR von `ok 16` geht jetzt ins Schieberegister. LF und `ok 17`
  einschließlich CR/LF sind schon veröffentlicht. Ein Zeichen
  startet beim späteren von UDR-Schreiben und Ende des Vorgängers.
  Der Sendemarker bleibt aus. LF endet bei −1.810. Mit 640 Takten
  Reaktion hat N21 rechtzeitig Kredit. N20 endet bei −486 + x.
  Zehn lückenlose Bytes verbinden die letzten fünf Bytes von N20
  mit den ersten fünf von N21. 61 ältere Bytes liegen im RX-Ring.
* Z wartet mit Ziel −400 und Schwelle 320 auf einer belegten Queue.
  Vor der ersten Gutschrift stehen 45.015 Takte und Stufe 15 bereit.
  Die Vergleiche liegen bei −2.961 und +40 mit TOP 3.000. Die
  Zeitbasis steigt zunächst auf 48.016, dann auf 51.017.
  E steht auf rückwärts mit Saldo −2 und Intervall 36. Timer0
  läuft mit Teiler 64 und OCR0A/B = 184/192. Timer3 steht bei
  Eintritt auf 2.000 und läuft mit Teiler 256. Die alte Frist
  7.000 läuft im Ausschnitt nicht ab.
* Der COMPB-Dienst verarbeitet einen fertigen ADC-Wert 107 beim
  Übergang von sechs auf sieben Proben. Keine Veröffentlichung
  oder erneute Abfrage im Ausschnitt. Die weiteren Ausgänge,
  Eingaben, Uhrphasen und der Reglerzustand sind Modellvorgaben.
  Nur die fünf Vektoren 17, 21, 22, 25 und 26 werden benötigt.

## Ablauf bei bereits negativer Z-Richtung

| Takt | Ereignis |
|---:|---|
| −2.932 bis −1.892 | Erster Timer1 wartet ohne Puls. Bei −2.100 und −2.000 läuft noch sein gesperrtes Ende. |
| −1.808 | TX schreibt nach 42 Takten das o von ACK17. Nach dem vorigen LF liegen 44 freie Takte. |
| −1.733 | COMPA führt den ersten E-Rückschritt aus und setzt OCR0A auf 225. |
| −1.279 | COMPB benötigt 333 Takte und setzt OCR0B auf null. |
| −486 | Das Leerzeichen von ACK17 beginnt. Die Zeichen 1 und 7 folgen bei +154 und +794. |
| +40 | Zweiter Timer1 unterbricht vor der CLI bei `0xe438`. Der erste RX liest Byte eins von N21 bei +238. |
| +679 | Steigende Z-Flanke. Die Auswahl an `0xec26` bei +794 nimmt TX an. |
| +832 | COMPA wird erneut fällig. Timer1 kehrt bei +1.479 vor die CLI zurück. |

Ein Auswahlrecht unmittelbar nach OUT auf SREG und ein weiteres
Modell mit einem vorgezogenen RJMP decken beide Reihenfolgen ab.
Der erste RX nach dem E-Puls liest **Byte zwei** von N21. Der Start
von Byte fünf bei 2.106 + x kann zuvor Byte vier verdrängen.

| Ausgangslage | Lesen von Byte zwei | Eindeutiger Verlust | Nur bei Ereignis zuerst |
|---|---:|---|---:|
| Z negativ, sofortige Auswahl | 2.111 | x = 1–4 | 5 |
| Z negativ, RJMP zuerst | 2.113 | x = 1–6 | 7 |
| Z positiv, Richtungswechsel | 835 oder 1.142 | keiner | keiner |

Der Wechsel an PL1 kostet zwölf Takte zusätzlich. Dadurch öffnet
sich der zweite Timer1 bei +802 statt +790. RX, E und TX passen
nun alle noch in Timer1. Geprüft sind x = 1 bis 10, beide
Start-/Lesereihenfolgen, beide SREG-Varianten und beide Richtungen.
Die 80 Fälle je Bild sind gezielte Gegenproben, keine Häufigkeiten.
Jede Ausführung endet nach der Entleerung des Empfängers vor dem
Abschluss des fünften N21-Bytes. Der Prüfer kontrolliert die
Befehlskosten, die Rückkehrkontexte und alle bis dahin übernommenen
Bytes. Die [vorausgehende Ausgabe](wait_chain.md) ist für diesen
Einstieg unter den dort genannten Bedingungen ausgeschlossen.
Der vollständige Druck bleibt offen.

## Wiederholung

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`. Die vier Programme stimmen
an 3.190 abgerufenen Befehlsadressen und in den Berichten überein.
SHA-256 der JSON-Zeile mit Zeilenumbruch ist
`079584bb681c0e1e2b63644b32198d46be2991c6fe6642187ee757857c7b63f0`.

```sh
python3 -B joint/wait_prior.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_prior_test
```

`prepared=True`, `conditional=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
