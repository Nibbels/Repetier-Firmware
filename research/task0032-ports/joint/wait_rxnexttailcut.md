# X44 · Eintrittszustände für N159 bis N175

Der [Prüfer](wait_rxnexttailcut.py) setzt die Referenzfahrt von
#2995 mit 17 Paketgrenzen und zwei Schleifenköpfen fort. Die
Zeitangaben zählen CPU-Takte ab C = 120.474.342. In jedem
Paket liegt der Eintritt nach der vollständigen Timer1-Rückkehr
und vor dem ersten Byteende. Alle vorherigen Bytes sind gelesen.
Kein freigegebenes Timer0-Flag ist am Eintritt fällig.

## Das Feature-Bit in N168

Der [Kalender](wait_rxnexttailgrid.md) enthält B30694 bei
15.590.106. Der zugehörige Dienst endet bei 15.590.436.
Der neue Schnitt nach X4700 liegt bei 15.592.034. Das
Feature-Bit ist dort noch gesetzt. Das geprüfte Wort 0x0100
unterscheidet sich von einem Temperaturauftrag. An allen
anderen Hauptschnitten ist dieses Wort null. Erst der
[gesonderte Vordergrundnachweis](wait_rxnexttailfg.md)
begrenzt die mögliche Auswertung des Bits.

## Volle Queue und Z-Korrektur

Die [Bewegungstabelle](wait_rxnexttailx.md) umfasst N116 bis
N132. Quelle ist der [Speicher nach X4484](wait_rxtailcut.md)
bei 14.735.289. Vom ersten Eintrag sind bereits drei Schritte
ausgeführt. Nach Prüfung des Restzählers wird dessen ursprüngliche
Länge für den Tabellenvergleich wiederhergestellt. Aktiver Eintrag
und beide Nachfolger stimmen an jedem Paketanfang über alle
65 Bytes mit dem erwarteten Stand überein.

In jeder der vier Pausenspuren finden bis zum Ende von N175
13 Entnahmen und 17 Veröffentlichungen statt. Der kleinste
Füllstand beträgt 36. Ab N169 stehen an allen Paketeintritten
40 Einträge im Ring. In N173 fällt der Füllstand zwischenzeitlich
auf 39.

Alle vier Spuren zeigen einen negativen Z-Puls bei 16.135.780
und 16.135.864 innerhalb des Timer1-Dienstes von 16.134.533
bis 16.137.083. Das erste Ereignis liegt nach dem Ende des
N172-Fensters bei 16.023.469. Vor dem N173-Eintritt bei
16.156.709 ist die Korrektur von −2 auf −3 ausgeführt.
Die beobachteten Zustände sind an PC, SP und die jeweilige
Speicher- und Registerprüfsumme gebunden. Andere
Unterbrechungsfolgen erfordern eine gemeinsame Zeitrechnung.

## Wiederholung

`joint.wait_rxnexttailcut` erhält die Ergebniszeilen POSTFG,
MORECUT, MORESPAN und TURNGRID, das Verzeichnis der vier
Pausenspuren, die Ergebniszeilen SHIFTGRID, TAILGRID und
NEXTTAILGRID und die sechs Simulationseingaben in der Reihenfolge
von [TURNCUT](wait_rxturncut.md). Die Ergebniszeilen enthalten LF.
Die [Tests](wait_rxnexttailcut_test.py) prüfen alle 17 Lagen
und die Ablehnung einer fehlenden Flanke.

SHA-256 von `WAIT_RXNEXTTAILCUT` samt LF
`9a43da3bf57b04c74c435afc4e004d8cc4629ea1f01530ab8888711774b6e29c`.
