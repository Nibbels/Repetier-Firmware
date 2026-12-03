# Unabhängiger B-Crosscheck des A-Kapazitätssatzes

## Urteil

**Der Satz über die letzte Q-Kreuzung, die dynamischen und konstanten ECMP-Ratio-Grenzen sowie die Erweiterung auf atomare Teiladditionen sind unter den angegebenen Quellvoraussetzungen schlüssig.** Die ursprünglichen vollständigen Kettenbeispiele bleiben unverändert gültig.

Für einen **neuen Analysebeginn zwischen nominalem Store und noch ausstehendem ECMP-Store** fehlte zunächst ein ausdrücklich benannter Carry-in-Vertrag. A hat ihn nach direktem Abgleich ergänzt. Die abschließend geprüfte Fassung führt `initial_extra` ein und verlangt ausdrücklich, den mitgebrachten Rest unter der fortbestehenden E-Maske **vor** weiterem physischem Service oder Lead-Publikation abzuschließen. Diese Reihenfolge ist für die scharfe neue Formel wesentlich und entspricht dem tatsächlichen Quellcode. Die ergänzten Negativkontrollen behalten sowohl die ausgelassene Extraaddition als auch die unzulässige Umordnung bei.

Es besteht damit kein offener algebraischer Einwand gegen diese Fassung. Der Satz ist weiterhin ein Kapazitäts-/Carry-Nachweis für deklarierte Eingaben, keine Rate-, Fertigstellungs-, Anfragealter- oder mechanische Freigabe.

## Geprüfte Bindungen

Gemeinsame qualifizierte Firmwarequelle: `7c4f5c6064f1130f30f4ba297d42db8ba93c0558`. Unabhängig gelesen wurden insbesondere `Repetier/ExtrusionOutput.h`, `Repetier/ExtrusionCompensation.h`, der gesperrte E-Transaktionsabschnitt in `Repetier/StepExecutor.cpp` sowie `ExtrusionOutput::startTimer` und `serviceTimerCompare` in `Repetier/HAL.cpp`.

Abschließend geprüfte A-Dateien unter `/workspace/scratch/2d5b162a1c4a/reviews/arrival-a`:

| Datei | SHA256 |
|---|---|
| `report.md` | `56f441b4308ded387c4f7d1ecdf3bac543147576bcaf1e2674c393a698f8f800` |
| `arrival_review.py` | `4d78a60739069cc2940d1fe8e4c8b57a4852b8a02e6093e81b428ec97d79aeca` |
| `results.json` | `391be12a07edace74bed3398af37a3951c1d1aa952642175458fe8e968e11414` |

Die Prüfung bestand aus unabhängiger algebraischer Herleitung, Quell- und Kontrollcodeprüfung sowie gezielter Ausführung der beiden Randfälle. As große endliche Kontrollmengen wurden hier nicht erneut als vermeintlich unabhängiger Beweis wiederholt.

## 1. Letzte Kreuzung von Q

Mit `Q=P-L` und `0<=L<=Lmax` verändert eine kohärente Lead-Publikation Q nicht. Ein physischer Puls hat das Vorzeichen von P und ändert Q um genau eine Einheit in Richtung `-L`. Weil P ganzzahlig ist, überquert dieser Schritt `-L` nicht. Daher kann Service Q oberhalb von 0 nicht erhöhen und unterhalb von `-Lmax` nicht absenken.

Für die obere Grenze setze `H=max(Q0,0)`. Liegt Q später über H, betrachte den letzten Zustand davor mit `Q<=H`. Ab der anschließenden Kreuzung bleibt Q über H; alle dortigen Serviceänderungen sind nichtpositiv. Der Anstieg kann also höchstens die Summe der nominalen/ECMP-Additionen eines zusammenhängenden Abschnitts ihrer geordneten Sequenz sein. Dessen maximale positive Summe ist `Dplus`. Somit `Q<=H+Dplus`. Symmetrisch gilt `Q>=min(Q0,-Lmax)-Dminus`.

Das Argument gilt bei beliebiger Verteilung zulässiger physischer Bedienung, auch ohne Bedienung. Es benutzt keine Zeit, Ankunftsrate oder gewünschte Rückstandsgrenze. Ausrichtung und Cooldown ändern Q nicht; Lebenszyklus-Discard/Reset ist ein eigener, ausdrücklich abzugrenzender Übergang.

Die No-Retry-Induktion ist ebenfalls schlüssig: Bei `Qupper<=16382`, `Qlower>=-32765`, gültigem Anfangszustand und tatsächlichem Leadbereich bis16383 bleiben sowohl das zweischrittige Admissionkriterium als auch alle dazwischen liegenden Pending-Additionen darstellbar. In diesem Bereich liegt die konservative P-Hülle innerhalb `[-32765,32765]`. Der mathematisch angeforderte Ablauf kann daher schrittweise auf den zugelassenen Quellenablauf übertragen werden. Das gilt für Advance; die andere Zulassungsregel ohne Advance darf daraus nicht abgeleitet werden.

## 2. Dynamische und konstante Ratio

Für jede vollständige nominale Transaktion gilt bei normalisiertem Rest die euklidische Beziehung:

```
U * sum(extra) = rho_start + sum(sign * ratio) - rho_end
```

Bei veränderlicher Ratio in `[0,R]` wird für eine positive Exkursion jede positive Transaktion mit `U+R`, jede negative mit `-U` nach oben beschränkt. Wegen `rho_start-rho_end<=U-1` ist die ganzzahlige Transaktionssumme höchstens die Aufrundung der gewichteten Summe geteilt durch U. Das Maximum über vollständige zusammenhängende Intervalle liefert genau die verwendete Konstruktion. Für die negative Richtung gilt dieselbe Rechnung mit vertauschten Vorzeichen. Da jedes gleichgerichtete Segment einen festen Vorzeichentyp seiner Gewichte hat, liegen die Extremstellen an Segmentgrenzen; die Kompression verliert keine erforderliche Grenze.

Bei tatsächlich konstanter Ratio r ist die gesamte quantisierte Zusatzsumme eines Intervalls dagegen eine Funktion seiner **vorzeichenbehafteten nominalen Summe** N. Ein positives Maximum benötigt N>0 und ist höchstens `N+ceil(r*N/U)`. Das ist für N>=0 monoton, sodass `Nplus+ceil(R*Nplus/U)` genügt. Die konstante Fassung ist folglich stärker, benötigt aber wirklich diese Prämisse. As Gegenfall mit Ratio R bei Vorwärts- und0 bei Rückwärtsschritten zeigt korrekt, warum die Fassung bei bloß begrenzter Ratio unzulässig ist.

Ratio-Publikation und Rest-Reset/-Restore bleiben getrennt. Ein normalisierter neu gespeicherter Rest ist keine sofortige E-Addition, kann aber die spätere Quantisierung ändern. Ohne Epochensplit oder zusätzliche Ladung darf er nicht in die Teleskoprechnung eingeschmuggelt werden.

## 3. Warum ganze Transaktionen atomare Zwischenstände abdecken

Eine vollständige nominale/ECMP-Transaktion besteht aus einer oder zwei gleichgerichteten Einheitsadditionen. Ein maximierendes positives Teilintervall der atomaren Folge kann positive angeschnittene Endtransaktionen vervollständigen und negative Endstücke entfernen; seine Summe sinkt dadurch nicht. Somit ist das größte atomare positive Intervall durch ein vollständiges Transaktionsintervall beschränkt. Die negative Richtung ist symmetrisch.

Für eine **von ihrem vollständigen Anfang an deklarierte Kette** decken die berechneten `Dplus/Dminus` deshalb auch spätere Zustände zwischen den beiden Pending-Stores ab. Es ist dort kein pauschales weiteres `+1` auf alle Kettenzahlen erforderlich. Derselbe Schluss entfernt jedoch keine Zeitfenster-Randladungen: Eine neue Analyse, die den unvollständigen Vorgänger ganz aus ihrer Eingabesequenz weglässt, besitzt eine andere Sequenz.

## 4. Frischer Analysebeginn mitten in der Transaktion

Nach dem nominalen Store ist dessen Addition bereits in Q0 enthalten. Die ECMP-Addition des begonnenen Vorgängers kann noch ausstehen. Kennt man dessen Richtung s, ist die noch offene Addition `delta in {0,s}`; ohne Richtungswissen genügt `[-1,1]`. Die nächste in `segments` angegebene Transaktion muss danach eine vollständig neue sein.

Der Gegenfall ist klein: Q0=0, keine zukünftige vollständige Transaktion, aber noch offenes Extra+1. Ohne Carry würde `q_envelope` die Obergrenze0 liefern; nach dem Extra gilt Q=1. Das alleinige Q0 und ein scheinbar normalisierter Rest reichen also nicht aus. Insbesondere kann ein Schnitt **nach dem nominalen Store, aber vor `addBaseStep`** noch einen normalisierten Rest besitzen und trotzdem die offene Addition verbergen.

As korrigierte Schnittstelle schließt den Vorgänger zunächst ab und normalisiert seinen Rest. Sie enthält sowohl den Zustand am Schnitt als auch den abgeschlossenen Vorgängerzustand:

```
Qlower = min(Q0, Q0+deltaLow, -Lmax) - Dminus
Qupper = max(Q0, Q0+deltaHigh, 0) + Dplus
```

Das Defaultintervall `(0,0)` setzt voraus, dass kein solcher Vorgänger fehlt. Eine tatsächliche Beobachtung nach bereits vollendetem Extra-Store, aber vor Restnormalisierung darf das Extra nicht nochmals zählen; dafür braucht der Zustandsvertrag die Transaktionsphase, nicht nur den Restwert. Ein Schnitt mitten in einem mehrbyteigen Store beziehungsweise inkohärenter P/L-Snapshot ist kein zulässiges mathematisches Q0. Er muss zuerst zu einem kohärenten Eigentümerzustand samt ausstehendem Rest rekonstruiert werden.

Alternativ darf eine ausdrücklich konservative Fensterhülle den vollständigen angeschnittenen Vorgänger als Randtransaktion behalten. Dann ist dessen Extra bereits in dieser Hülle enthalten; eine zusätzliche `initial_extra`-Ladung ist dafür nicht nochmals erforderlich. Die bestehenden vollständigen angeschnittenen Vektor-/Split-Store-Ladungen bleiben unverändert. Entscheidend ist, keine Vorgänger-Addition aus **beiden** Verträgen zu entfernen.

### Die Reihenfolge vor erneutem Service ist wesentlich

Der scharfe Initialintervallansatz erlaubt keinen physischen Service vor dem offenen Extra. Andernfalls wäre beispielsweise `Q0=-9`, `L=Lmax=10`, Extra-1 problematisch: Die Formel liefert zunächst lower=-10; ein vorgezogener positiver Puls macht Q=-10, danach macht das Extra Q=-11.

Im tatsächlichen Quellabschnitt erfolgt `forbidInterrupts` vor den E-Guardprüfungen, dem nominalen Store, `addBaseStep`, dem Extra-Store und `consumeExtraStep`. Weder `ExtrusionOutput::addSteps` noch dessen `startTimer` öffnet I. Die konkrete Umordnung ist somit ausgeschlossen. A hat genau diese Prämisse jetzt ausdrücklich dokumentiert und die neue Randkontrolle so geändert, dass das mitgebrachte Extra zuerst abgeschlossen wird. Der abstrakte Gegenfall bleibt als ausgeschlossene Umordnung erhalten. Das wurde gezielt nachgeprüft.

Sollte ein späterer Quellenumbau E-Service zwischen diesen Teilen zulassen, reicht die scharfe Initialintervallformel nicht mehr ohne Neubewertung. Eine breitere, unabhängige Behandlung wäre, die verbliebene Addition als normales erstes Atom der neuen Additionsfolge zu behalten; dadurch trägt sie auch gegenüber dem Service-Zielbereich ihre eigene gerichtete Exkursion. Genau deshalb muss die geprüfte Quellmaske in der Übertragungsliste stehen.

## Abschluss und Integrationsgrenze

Die korrigierte A-Fassung erfüllt die geprüfte algebraische Teilverpflichtung. Vollständige Kettenbeispiele, dynamische/konstante Trennung und die benannte Randladung passen zusammen. Der Carry ist keine Voraussetzung für eine erfundene globale Zeitrate und erzeugt keine Garantie für das Wandzeitalter eines gehaltenen Einzelereignisses.

Bei Übertragung sind weiterhin die vollständige nominale/ECMP-Reihenfolge, Ratio-/Rest-Epochen, der Leadbereich, die Admissiongrenzen und die Maskierung bis zur Vorgängernormalisierung zu binden. Bestehende B-Berichte und Rohdaten wurden für diesen Crosscheck nicht verändert.
