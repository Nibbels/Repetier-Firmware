# X44 · Terminalzustand vor dem Timer1-Eintritt

Im regulären Bewegungspfad sieht der Timer1, der den aktiven Schritt
bei `0x2d216` erreicht, an `0xe632` das Terminalbyte null. Die
[Eintrittsprüfung](step_grant_entry.md) leitet das aus dem unveränderten
Direktzustand ab. Die [Rückwärtsprüfung](step_terminal.py) überträgt
diese Eigenschaft auf die letzten Vordergrundbefehle und die darin
möglichen früheren Interrupts von Arduino #2995.

In den sechs fremden Interrupts gibt es keinen direkten Schreiber
des Terminalbytes. Im Timer1 erreicht der Prüfer genau zwei direkte
Schreibstellen. Vor `0x246e6` steht in jedem Kontext die Zuweisung
von 2, vor `0x246f2` die Zuweisung von 1. Keiner der beiden Werte
kann vor dem betrachteten Schritt wieder zu null werden. Es gelten
die bisherigen Annahmen zur Registererhaltung und zur Eigentümerschaft
aller indirekten Zugriffe.

Für `0xe432`, `0xe434`, `0xe436`, `0xe438`, `0xf08a` und `0x2b4f6`
durchläuft der Prüfer alle Ketten von drei vorangehenden Befehlen.
Bei elf weiteren CLI-Stellen prüft er das unmittelbar vorangehende IN.
Keiner der Befehle kann das Terminalbyte zurücksetzen. Damit sehen auch
dort beginnende Timer1-Aufrufe den normalen Zustand, wie ihn die
[Zählerprüfung](step_clock.md) voraussetzt. Ob eine Auswahl an diesen
Befehlen möglich war, wird jeweils getrennt geprüft. Die Folgerung
verlangt das tatsächliche Erreichen des Schritts. Für andere Rückwege
folgt daraus keine Einschränkung.

Die [Gegenproben](step_terminal_test.py) setzen einen der beiden Werte
auf null oder ersetzen einen Vorgänger durch einen Speicherzugriff,
Aufruf oder eine Änderung der Interruptfreigabe. Die verknüpfte Rechnung
läuft gemeinsam mit der Prüfung der weiteren Paare.
`releaseProof=False`.
