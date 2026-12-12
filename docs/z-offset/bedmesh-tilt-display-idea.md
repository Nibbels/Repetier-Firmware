# Bettneigung auf dem Vierzeilen-LCD

**Zurückgestellte Idee vom 12.12.2026.** Falls man später die Neigung des Druckbetts (Tilt) beurteilen möchte, könnte eine kleine Höhenkarte des aktiven Meshes zeigen, welche Seite oder Ecke höher liegt. Beim Ausbau von M3904 bleibt diese Anzeige außen vor.

## Mögliche Darstellung

Die vier LCD-Zeilen bilden vier Bereiche des Betts ab. Auf dem 16×4-Display könnten vier Spalten für die Karte reichen, auf dem 20×4-Display wären auch sechs möglich. Rechts daneben stehen Minimum und Maximum des gesamten aktiven Meshes in Millimetern.

Beispiel für 16×4 mit fiktiven Messwerten

```text
--0+  Min -0.634
-0++  Max -0.093
0+++
++++
```

Links oben liegt im Beispiel die tiefere, rechts unten die höhere Ecke. Die Zeichen zeigen die Höhe relativ zu einem gemeinsamen Bezugswert. Auch bei zwei negativen Extremwerten kann ein Bereich mit `+` markiert sein. `0` steht für einen Bereich nahe dem Bezugswert. Die genaue Bezugshöhe, die Schwellen und die Zuordnung von Vorder- und Hinterkante bleiben offen.

## Mögliche spätere Prüfung

Bei ausreichender Flash- und SRAM-Reserve prüfen, ob ein einziger Durchlauf über die vorhandenen Messpunkte für Min/Max und die Zuordnung zu 4×4 oder 4×6 Feldern genügt. Die Karte soll eine Schräglage auf einen Blick erkennbar machen. Lokale Unebenheiten können das Bild ebenfalls beeinflussen. Eine Winkelbestimmung oder automatische Tilt-Korrektur ist nicht vorgesehen.
