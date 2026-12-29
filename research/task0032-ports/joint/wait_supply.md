# X44 · Die beiden Bestätigungen vor N21 reichen nicht

**Der normale Sendeweg zum vorbereiteten Verlust scheidet unter
den folgenden Bedingungen auch mit dem vorigen Timer1 aus.**
Das gilt für alle 22 Positionen im G1, vier vorgelagerte
Zeichenstarts und 32 Empfangslagen. Beide Gründe für den Paketbeginn
sind abgedeckt. Im engsten Fall fehlen 236 Takte zur verlangten
Verzögerung der Bestätigung. Das ist keine verfügbare CPU-Reserve.

Der [Prüfer](wait_supply.py) verwendet die drei Hotend-Verläufe
bei kaltem Bett sowie beide Aufrufe in den drei
[Zweikanal-Verläufen](wait_ack.md). Die vier Programme führen
den jeweiligen Regler isoliert aus. Die Rechnung verknüpft die
dabei abgerufenen Befehle mit Zeitgrenzen für unterbrochene
Ausführungen. Sie beginnt vor dem [vorbereiteten Ausschnitt](wait_prior.md)
und erzeugt keinen neuen vollständigen Drucklauf.

## Gemeinsame Bedingungen

* Fünf offene Pakete, 640 Takte je Byte und für die Hostreaktion,
  22 Bytes je G1. N18 bis N20 sind noch nicht verarbeitet. Nach
  dem LF von ACK15 kommen nur `ok 16` und `ok 17` mit CR und LF.
  Beide Antworten sind vollständig vor Reglerbeginn veröffentlicht.
  Keine späteren Schreibaufträge, Statusmeldungen oder Resends.
  Kein früherer Empfangsverlust und keine Unterbrechung innerhalb
  eines Pakets. Es gelten die [Bedingungen für den normalen TX](wait_shifts.md).
* Null ist der Eintritt in die betrachtete Heizfunktion, 40 Takte
  vor der CLI. Die [Timer1-Vergleiche 11 bis 15](wait_zbound.md)
  und [Vergleich 16](wait_bridge.md) warten ohne Puls. Es gelten
  die dort genannten Eintrittsbedingungen, Zeitgutschriften und
  Rückwege. Kein fremder Schreiber, keine verlorenen Timerflags
  und keine Veränderung des nachgewiesenen Reglerwegs durch die
  eingeschobenen Dienste. Vor Reglerbeginn höchstens 163 Takte bis
  zur nächsten Vordergrundauswahl. Vor Vergleich 11 kein älterer
  Timer1 oder B mehr aktiv oder ausstehend. Für B genügt alternativ
  die [verlängerte autonome Vorgeschichte](wait_counts.md).
* Timer0 bei null auf 213 mit der geprüften Taktphase. Festes
  E-Intervall 36 ohne erneute Aktivierung, vorheriger E-Puls wie
  [beim Zeichenvergleich](wait_shifts.md). Warmer PWM-Betrieb nach
  [der Dienstrechnung](wait_counts.md). Nach B bei −5.376 und
  vor B bei −1.280 stehen Heizzähler und ADC-Probenzähler auf
  zwölf und sechs. Für die Zähler ist kein besonderer
  Vordergrundzustand bei −3.090 erforderlich. Die Auswahl der
  Dienste muss nicht mit dem früheren Versuch übereinstimmen.
* Die [acht nötigen Zeichen](wait_shifts.md) schließen den Fall
  eines durch ACK16 bestimmten Paketbeginns bereits aus. Im
  Folgenden schließt N21 unmittelbar an N20 an. Bei Position j liegt
  das letzte Byteende von N20 bei s + x − j × 640. Das vollständige
  LF von ACK15 muss daher spätestens bei
  −486 + 32 − 23 × 640 = **−15.174** beendet sein.

Es reicht, den **Beginn des LF von ACK16 bis −3.200** zu zeigen.
Danach könnten nur noch sieben Zeichen beginnen. Vom spätesten
Ende der älteren Antwort bis dahin liegen 11.974 Takte. Das
Argument setzt keine feste Stelle eines Zeichens in der Antwort
auf N17 voraus.

## Reglerbeginn ab −15.174

Nach −3.200 liegen der vorangehende Timer1 mit mindestens 1.038
eigenen Takten, der E-Puls mit 231, B mit mindestens 232 und die
letzten fünf RX mit je 82. Alle fünf Abschlüsse liegen ab −3.048.
Spätestens bei null sind die Dienste fertig. Von den fünf erzwungenen
Zeichenstarts kann nur der erste schon vor dem Schnitt geladen sein.
Vier weitere TX mit je 74 fallen vollständig in diesen Abschnitt.
Das belegt mindestens 2.207 Takte. Höchstens 993 eigene Reglertakte verbleiben ab dem Schnitt.

Wartet LF16 beim Schnitt noch auf den Start, dürfen bis dahin
höchstens sieben [geschlossene Intervalle zu je 640 eigenen
Takten](wait_ack.md) freie Auswahlstellen verdecken. Eine
Anfangsbelegung von UDR verbraucht selbst schon eines der sieben
Zeichen. Ein angeschnittener TX bekommt sein ganzes Intervall.
Nur Auswahlstellen strikt vor dem erreichten Mindestpräfix zählen.
Jede übrige Stelle erfordert einen Dienst von mindestens 66 Takten.
Die jeweilige Untergrenze widerspricht den verfügbaren 11.974.

| Aufruf | PID-Verlauf | Mindestens eigene Takte bis Schnitt | Auswahlstellen | Übrig | Mindestens insgesamt |
|---|---|---:|---:|---:|---:|
| Hotend allein | Erstwert | 4.764 | 2.870 | 129 | 13.278 |
| Hotend allein | Konstant | 5.295 | 3.239 | 356 | 28.791 |
| Hotend allein | Steigung eins | 6.610 | 4.223 | 1.126 | 80.926 |
| Hotend mit Bett | Erstwert | 5.271 | 3.366 | 337 | 27.513 |
| Hotend mit Bett | Konstant | 5.794 | 3.727 | 636 | 47.770 |
| Hotend mit Bett | Steigung eins | 7.089 | 4.706 | 1.428 | 101.337 |
| Bett | Erstwert | 11.912 | 7.359 | 4.056 | 279.608 |
| Bett | Konstant | 13.020 | 8.140 | 4.812 | 330.612 |
| Bett | Steigung eins | 15.538 | 10.033 | 6.563 | 448.696 |

## Früherer Reglerbeginn

**Dienste im Fenster.** Bis zu fünf autonome A sind möglich, denn
11.974 + 231 < 5 × 2.470. Bei bis zu zwei fertigen Bytes kommen
höchstens 19 neue Abschlüsse hinzu, bei drei fertigen höchstens
18 wegen der 608 Takte bis zum nächsten Abschluss. Mit einer
laufenden Lesung sind es höchstens 22 RX. Vergleich 11 hat den
älteren Überlauf und B vor dem Fenster erledigt. Ein Überlauf
und drei B mit 354, 354 und 423 Takten bleiben. Auch für das
folgende B genügen 423. Die frühere 381-Takt-Sperre im Bettverlauf
passt damit in die ursprüngliche Timer1-Schranke, denn
381 + 423 ≤ 163 + 691. Auch ohne B bleibt diese pauschale Summe
ausreichend. Die Sperre endet spätestens bei −6.220 eigenen
Takten, also auch in der gemeinsamen Uhr vor Vergleich 15.
Für dessen Übergang bleibt die kürzere Grenze gültig.

**Warten bis zum nächsten Zeichen.** Wie in der [ursprünglichen
Rechnung](wait_chain.md) zählt jeder kurze Abschnitt bis zum
nächsten Zeichenstart mit 640. Dauert ein Abschnitt länger, ist
UDR bis zum nächsten Schreibdienst durchgehend frei. Rest des
vorherigen TX und Schreiben kosten zusammen höchstens 74.
Das gilt auch für den letzten noch offenen Abschnitt beim Schnitt.
Bis zu fünf Vordergrundtakte je langem Abschnitt und je Dienst
zuzüglich aller Mehrtakte genügen. Die 36 Dienste enthalten
vier Timer1 und den gesperrten Rest von Vergleich 11 mit höchstens
184 Takten. Die übrigen 31 sind A, B, Überlauf und RX.
Der Mehrbetrag für längere Vordergrundabstände ist 214 beim
Hotend. Das Bett benötigt weitere 581 für die Abstände 381,
22, 163, 15, 15 und 15.

Ein durchgehend freies UDR kann die zehn Timer1-Öffnungen nicht
ohne TX durchlaufen. Bei k langen Abschnitten gelten daher zugleich
zwei Grenzen für die vier ganzen Timer1.

1. Je Abschnitt höchstens 1.042 − 165 + 433 eigene Takte.
2. Höchstens min(k, 4) verschiedene Timer1 enthalten den Anfang
   eines langen Abschnitts. Jeder kostet höchstens 1.042. Alle
   übrigen können höchstens bis zur zehnten Öffnung mit je 433
   beitragen. Ein zweiter langer Abschnitt im selben Timer1 würde
   diesen schon zur ersten Gruppe zählen.

| Lange Abschnitte | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hotend | 9.233 | 9.982 | 10.731 | 11.109 | 11.157 | 10.596 | 10.035 | 9.474 |
| Bett | 9.814 | 10.563 | 11.312 | 11.690 | 11.738 | 11.177 | 10.616 | 10.055 |

Damit muss LF16 früh genug begonnen haben. Die [Gegenproben](wait_supply_test.py)
belasten das Hotend zusätzlich mit einem A, einem RX, drei B zu
423 und einem Überlauf zu 111. Es bleiben dort 330 Takte. Ein
weiteres Ausgabezeichen würde beim Bett die Schranke aufheben.

## Nachprüfung

Der [gemeinsame Lauf](wait_history.md) wiederholt auch die
Einzelprüfungen für PWM, Timer1 und die Ausgabe. Die Preisrechnung
des Graphen erfolgt auf Arduino #2995. Die vier Programme stimmen
im Reglervergleich an 3.353 abgerufenen Befehlsadressen überein.
Für `joint/wait_supply.py` mit Quellstand und den vier Archiven
2995, 1431, 3000, 1436 ist SHA-256 der sortierten JSON-Zeile mit LF
`c5e17ab066cb0f8fbf2ca7a03fcc13d57740cb4279a20c62f2237f67a079bc27`.

Die Eingrenzung gilt für die beschriebene Vorgeschichte mit
unveränderter Queue und dem gewöhnlichen Fünf-Paket-Sender.
Andere Vergleichsraster, Ausgabearten und beliebige Druckaufträge
sind damit weiter offen. Keine Aussage über die Häufigkeit am Drucker.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
