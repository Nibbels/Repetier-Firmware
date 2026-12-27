# Solo · Wann der Vorhalt bei konstanter Rate feststeht

Der [Versuch](solo_advance_cache.py) ergänzt die [ein Byte große Phasenangabe](solo_cruise_host.md) um den Wert `Settled`. Er benötigt kein zusätzliches Zustandsfeld. Wenn Timer1 die gleiche positive Rate in derselben Bewegung hält und der Vorhalt bereits dem ganzzahligen Anteil des Q16-Produkts entspricht, kann ein weiterer Aufruf weder den Vorhalt noch den Saldo verändern. Der beschleunigte Pfad spart Multiplikation und Veröffentlichungsprüfung. Ein gesperrter Zugriff auf den tatsächlichen Vorhalt bleibt erhalten.

## Voraussetzungen

- Bei jeder Aktivierung, Wiederholung oder Wiederaufnahme setzt `initializeQueuedEnergy` die Phase vor der ersten Vorhaltberechnung zurück. Die Verstärkung `stepProfile.advanceL` stammt aus der vorbereiteten Bewegung und bleibt im aktiven Eintrag unverändert. Ein geänderter Faktor im nächsten Eintrag erfordert wieder das vollständige Produkt.
- Erst nach einem erfolgreich abgeschlossenen Schritt im Zustand `Cruise` darf die neue Phase entstehen. Timer1 prüft unter der bisherigen Ausgabesperre nach `trackLead`, ob der Vorhalt exakt der **positiven** abgerundeten Anforderung entspricht. Im Beispiel mit 14.939 Schritten/s und Faktor 96 ergibt sich 21,88. Der Wert 21 erfüllt die Prüfung. Ein gehaltener Wert 22 muss weiter auf verfügbare Grundschritte reagieren.
- Bei einer neuen Berechnung der nächsten Periode, etwa durch eine andere Digit-Flow-Skala oder beim Bremsen, geht die Markierung verloren. Eine begonnene Bewegung darf ihren aktuellen Schritt noch mit der bereits gewählten Rate beenden. Ein abgelehnter Schritt verbraucht die Bewegung nicht.
- Nur Timer1 setzt positiven Vorhalt. Timer0 bedient die ausstehenden Schritte. Drucksperre, Rücksetzen, Leerung und Leerlauf können den Vorhalt auf null setzen. Deshalb liest der schnelle Pfad den aktuellen Vorhalt unter Sperre. Bei null folgen die bisherigen Prüfungen einschließlich einer erneuten Prüfung auf Drucksperre, Maschinenfehler und abgelaufene Heizfreigabe. Bei direkter Bewegung oder Sollrate null gilt immer der vollständige Pfad.

## Gegenprüfungen für steady, sooner, level und ahead

Der reguläre Hosttest ersetzt die Vorhaltberechnung durch einen leeren Aufruf. Er prüft die Bewegung, die Schrittzulassung und den Zustandswechsel. Für alle vier Varianten bestehen die vier Hostkonfigurationen. Der zusätzliche [Periodenvergleich](solo_cruise_host.py) prüft 749.469 Entscheidungen, darunter 5.096 Treffer mit identischer Neuberechnung. Die 22 gezielten Grenzfälle umfassen zwei konservative Neuberechnungen.

Der [Lebensdauertest](solo_advance_lifetime.py) setzt die Markierung vor jeder Aktivierung künstlich auf gültig und erzwingt sie auch bei jeder geeigneten konstanten Rate unabhängig vom echten E-Zustand. In 19.087 Aktivierungen wurde der alte Zustand vor dem ersten Aufruf gelöscht. Alle 763.460 erfolgreichen Periodenberechnungen verlassen die Funktion ohne Markierung. Bei 363 künstlichen Markierungen und 5.094 folgenden Wiederverwendungen stimmen Eintrag, Rate und Faktor überein. Das prüft die Lebensdauer anhand dieser Abläufe.

Der [Ausgabetest](solo_advance_cache_host.py) verwendet den tatsächlichen Code von `updateAdvanceSteps`, den Kandidaten-Header und das vorhandene Timer0-Modell. Ein unabhängiger Vergleich berechnet den erlaubten Zielwert aus unterem und oberem ganzzahligen Nachbarn, Vorhalt und Saldo. Pro Durchlauf stimmen 7.876.564 Aktualisierungen überein, davon 2.274.070 abgekürzte und 1.232.442 mit gehaltenem Bruchteil. Geprüft werden unter anderem ausstehende Grundschritte mit und ohne zwischenzeitlichen Timerdienst, Sperren, Leerlauf, Direktbewegungen und Bremsung bis null. Fünf absichtliche Änderungen werden erkannt. Die Tests liefern keine allgemeine Zeitgrenze für Interrupts. Insbesondere muss auch die unveränderte vollständige Berechnung mit der **zusätzlichen** Abfrage des Zielwerts unter Sperre im verknüpften Programm gemessen werden.

## Wiederholung

`CURRENT` steht für den Quellstand `1b16d032`, `CHECKER` für `22defc36`, `R` für dieses Prüfverzeichnis und `g` für das Verzeichnis der beiden vorbereiteten lokalen Bilder. Die Ausgabeverzeichnisse des regulären Prüfers müssen neu sein.

```sh
set -eu
for name in steady sooner level ahead
do
    b="$g/$name"
    python3 -B "$CHECKER/tools/task0032/current-direct-energy-replay.py" \
        --source "$CURRENT/Repetier" --candidate "$b/source/Repetier" --out "$b-host"
    python3 -B "$R/solo_cruise_host.py" "$CURRENT" "$b/source" "$b-host"
    python3 -B "$R/solo_advance_lifetime.py" "$CURRENT" "$b/source" "$b-host"
    python3 -B "$R/solo_advance_cache_host.py" "$CURRENT" "$b/source"
done
```
