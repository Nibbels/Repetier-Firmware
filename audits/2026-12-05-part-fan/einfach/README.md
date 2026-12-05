# Bauteillüfter einrichten

**Empfohlener Bedienablauf für X24.** Im Druckmenü steht weiterhin „Bauteillüfter 0–100 %“. Zum Einrichten gibt es einen Menüpunkt „Lüfter einrichten“. Er ermittelt zuerst, ob sich der angeschlossene Lüfter mit einer bestimmten Pulsfolge überhaupt regeln lässt. Anschließend stellt der Benutzer seine Grenzen selbst ein.

| Am Drucker | Was der Benutzer tut |
| --- | --- |
| **Taktung testen** | Mit + und − langsam, schneller und wieder langsam stellen. Einen Moment warten, bis die Drehzahl sich eingependelt hat. Folgen alle angeschlossenen Lüfter erkennbar und laufen sie auf beiden Stufen gleichmäßig? **Passt** führt direkt zum Minimum. **Andere testen** beginnt mit einer anderen Pulsfolge bei AUS. |
| **Minimum setzen** | Den Lüfter bei Bedarf weiter herunterstellen und die kleinste gewünschte stabile Stufe wählen. Mit OK ausschalten, den tatsächlichen Stillstand abwarten und mit OK genau diese Stufe erneut starten. Laufen alle an und weiter, das Minimum bestätigen. Sonst mit + etwas erhöhen und den Start wiederholen. |
| **Maximum setzen** | Mit + und − die gewünschte höchste Kühlung wählen. **Speichern** übernimmt Taktung, Minimum und Maximum gemeinsam. Zurück verwirft den Versuch und schaltet die Vorschau aus. |

Einzelne Tastendrücke ermöglichen Feineinstellung, Gedrückthalten der Pfeiltaste kann die normale Tastenwiederholung nutzen. Beim ersten Schritt sind es beliebig wählbare Probestufen. Feste Prüfpunkte wie 25 und 75 Prozent könnten bei einem schmalen Regelbereich beide gleich wirken. Die Werkstaktung reicht, sobald sie einen brauchbaren Unterschied zeigt. Bei erfolgloser Suche lautet die Rückmeldung „Kein Regelbereich gefunden“. Das bisherige Profil bleibt dann gültig. Ein Drehzahl- oder Luftstromsensor ist für diese Bedienung nicht vorausgesetzt.

## Auswahl der Pulsfolge

| Erste Probe ab Werk | PWM-Teiler | Nominelle Frequenz |
| --- | ---: | ---: |
| RF1000 | 1 | 15,26 Hz |
| RF2000 und RF2000 mit X44-Umbau | 3 | 5,09 Hz |
| RF2000v2 | 5 | 3,05 Hz |

Bei erneutem Einrichten kann der Aufrufer die bereits bewährte Taktung als erste Probe übergeben. „Andere testen“ probiert zuerst PDM und anschließend verschiedene PWM-Pulslängen. Die interne Reihenfolge der PWM-Teiler ist 1, 7, 3, 5, 2, 4, 6. Die erste Probe wird übersprungen, wenn sie in der Liste wiederkehrt. Bei PDM verwendet die Firmware in jedem Timer-Tick denselben Akkumulator, der PWM-Teiler kommt dort nicht vor. Damit ergeben sich insgesamt höchstens acht verschiedene Versuche. [PWM/PDM im geprüften Firmwarestand](https://github.com/Nibbels/Repetier-Firmware/blob/acbca7e8a2a9438274995afefa1d8274ec37ad54/Repetier/HAL.cpp#L1407-L1431)

Die Vorschau arbeitet direkt mit dem jeweiligen Rohstellwert im zulässigen Bereich des konkreten Anschlusses. Min/Max des bisherigen Profils und dessen Anlaufkick würden die Beurteilung einer anderen Pulsfolge verfälschen. Bei einem Wechsel schaltet der Ausgang aus und beginnt mit zurückgesetzter PWM-Phase bzw. PDM-Akkumulator. Der Anwender gibt weder Hertz noch Milliampere ein. Bei der einfachen Variante bestimmt ein gelungener Start ohne Kick das manuelle Minimum. Wer bewusst noch weiter herunterregeln will, bräuchte dafür eine gesondert erprobte Anlaufhilfe.

## Entwicklungsstand

Der [kleine Vordergrund-Prototyp](FanSetup.h) liefert die Werte für einen vorhandenen Ausgangstreiber. Ein Min/Max-Paar wird erst zurückgegeben, nachdem der Bediener den Start bestätigt und ein höheres Maximum gewählt hat. Die [Bedienreplays](test.cpp) prüfen die Reihenfolge, die Einzelschritte, Abbruch und Übernahme. Das [Pin-Replay](pin_replay.py) führt den X24-Timerzweig aus dem oben genannten Firmwarestand aus. Die Aus- und Reset-Übergabe für einen neuen Versuch ist im simulierten Port implementiert. [Prüfergebnisse](checks.txt)

Für den Einbau sind die Anschlussgrenzen je Pulsform, die Anbindung an LCD und HAL sowie ein gemeinsamer EEPROM-Schreibvorgang offen. Der bestehende Speichervertrag verlangt maximal 254 und mindestens 16 Rohschritte Abstand. Engere bestätigte Bereiche und ein ausdrücklich zugelassener Rohwert 255 brauchen eine passende Validierung. Der bisherige Slicer-Vollbefehl umgeht das gespeicherte Maximum. Im eingelernten Profil soll AUS wirklich AUS und der Vollbefehl das gewählte Maximum sein. Der Prototyp wurde am Host geprüft. Mechanisches Verhalten und Bedienung am Drucker stehen aus.
