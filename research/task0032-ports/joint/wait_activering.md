# X44 · Letzte Vollmeldung beim Senden von `wait`

**Der Parser bleibt bei höchstens 198 ms, auch ohne Mindestlänge
der X-Segmente und ohne positive innere Wurzel.** Die Grenze von
[188 ms](wait_activeend.md) für lange reguläre Segmente bleibt gültig.
Beide Rechnungen erlauben einen sofort wieder fälligen Timer1 bei
noch offener Z-Korrektur. Keine verlangt eine Lesefrist von 1.279
Takten für den Ausschluss dieser Wiederholungsanforderung.

## Was bis zum ersten Byteende zählt

Es gelten die Betriebs-, UART- und Zeitbedingungen aus der
[Rechnung für das letzte Byte](wait_activeend.md), die
[Öffnungen in Timer1](wait_activecharge.md) und die regulären
[X-Wege mit ruhendem Vordergrundplaner](wait_activeamort.md).
Wir übernehmen sämtliche Vordergrund-, TX- und Fremddienstkosten
der [ersten Probe](wait_activehead.md). Geändert wird nur die Zahl
der Timer1-Aufrufe bis zum ersten Byteende des Pakets. Die davor
liegende Rechnung ist RX-frei. Auch ein am rechten Rand nur
angeschnittener Aufruf zählt voll.

Der [Prüfer](wait_activering.py) betrachtet die **erste** Tail-Lesung
bei `0x2a06a` für jedes der sechs Zeichen. Bei freiem Platz reichen
acht Positionen bis zum Eintritt in `0x2a092`, danach 20. Dasselbe
gilt für ein Präfix, das noch vor Abschluss der ersten Probe endet.
Sind alle bisherigen Proben frei, genügen 72 + 45 + 6 × 28 = **285**
Timer1. Die 72 gehören zum Leser und die 45 zum Aufrufrahmen.

## Wenn mindestens eine Probe voll war

Vor der letzten vollen Erstprobe seien d der sechs Zeichen schon
veröffentlicht. Von Eintritt in `0x815e` bis einschließlich dieser
LDS gilt für Anfangsbelegung q und Zahl der Entnahmen x

`63 = q + d − x`.

Nur der Vordergrund veröffentlicht. Damit ist x höchstens d und der
Ring enthält jederzeit mindestens 63 − d ≥ 58 Bytes. UDRIE0 bleibt
gesetzt. Kein TX kann leer laufen. Der Prüfer erfasst alle 63
Befehle der vier Teilfunktionen. I bleibt gesetzt, ein gültiger
indirekter Speicherzugriff bleibt im Ring.

* Eine Position umfasst den Vordergrundbefehl und einen etwaigen
  Dienst davor samt allen Verschachtelungen. Höchstens d Positionen
  enthalten TX, auch wenn manche mehrere Bytes entnehmen.
* Dazwischen und an den Rändern liegen höchstens d + 1 Abschnitte
  ganzer Positionen ohne TX. Am linken Rand eines jeden Abschnitts
  darf UDR erneut belegt sein. Bis einschließlich Takt 641 passen
  höchstens vier vollständige Timer1, dazu einer über der Grenze.
  Bei sichtbarer Bereitschaft erlaubt die Rechnung der ersten Probe
  höchstens zwei weitere. Zusammen höchstens 7(d + 1) + d.
* Dieser Abschnitt ersetzt mindestens die ersten zehn Rahmenbefehle,
  ab CALL bei `0x815e` bis CALL bei `0x6dd0`, die d früheren Schreiber
  und die ersten sechs Befehle des letzten vollen Schreibers. Die
  übrigen Rahmenbefehle dürfen auch doppelt gezählt werden. Für den
  letzten vollen Schreiber bleiben 46 − 6 Positionen einschließlich
  seiner Schleifenreserve. Danach genügen 28 je Zeichen.

| Letzte volle Erstprobe | keine | w | a | i | t | CR | LF |
|---|---:|---:|---:|---:|---:|---:|---:|
| Timer1 höchstens | 285 | 294 | 274 | 254 | 234 | 214 | 194 |

## Kosten auch bei kurzer Bewegung

Bei einer unveränderten Queue mit 40 Plätzen und je einer möglichen
Wiederholung gibt es höchstens 80 Initialisierungen. Keine neue
Veröffentlichung, Unterbrechung mit Neuaktivierung oder Änderung der
Skala. Pro Segment reicht eine Skalendivision, zusätzlich eine für
den linken Rand. Die Ruheperiode darf nun in jedem Aufruf vorkommen.
Der Prüfer kontrolliert für **jede** Markenkombination beider Graphen
den Preis 6.157 plus 3.780 bei Initialisierung plus 781 bei Division.
Das gilt auch bei gleichzeitigem Segmentabschluss. Zum Beispiel
kostet Marke 7 ohne Division 9.933 bei erlaubten 9.937 Takten.

Mit zwei zusätzlichen COMPA je Aufruf genügen
`294 × (6.157 + 462) + 80 × 3.780 + 81 × 781 = 2.311.647` Takte.
Das erste Byte endet spätestens nach 3.076.815 Takten. Mit 21 × 640
und dem Nachlauf von 47.523 liegt die Uhrprobe spätestens bei
3.137.778 Takten. Die [Tests](wait_activering_test.py) prüfen auch
den Sprung über die Altersgrenze zwischen 298 und 299 Aufrufen bei
unveränderten übrigen Kosten. Die Rechnung schließt einen vorherigen
UART-Fehler nicht aus.

```sh
python3 -B -m unittest joint.wait_activering_test
python3 -B joint/wait_activering.py "$W/source" "$W/2995.zip" "$W/Csrc" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt LF
`e176d5b5466923928f2a6d78faa2b456a10656249997ef1f41bd1cb16f6be5c7`.
