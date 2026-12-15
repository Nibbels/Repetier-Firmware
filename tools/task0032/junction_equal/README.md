# Equal rest-rate projections on the paired RF2000 trial

These are diagnostic tools for #289. Use the paired Repetier tree at 93d920ff and a clean copy of this folder for the host experiment. It runs the original pair oracle with the temporary equal-rate path, including intentionally different projection keys and invalid inputs. It does not modify the firmware.

For the linked observation use the fixed B64 meter made from 4e6ec3cb with g1_rx_ring.py bind paired fixed 64 --extended-offsets. The instrumented run requires the original 248fdb4d local archive and RF2000 ELF, the 186 producer sources and the original 96-command credit replay at feed 60 with Advance. Keep generated files outside the repository. Run from a temporary directory, using absolute input paths.

```sh
python3 -B "$tools/junction_equal/capture.py" "$tools" "$meter" "$archive" "$evidence" "$original" > replay.log
tail -n1 replay.log > calls.json
python3 -B "$tools/junction_equal/analyze.py" "$original" calls.json
python3 -B "$tools/junction_equal/host.py" "$firmware"
```

The measured intervals are costs in the unchanged program. The matching branch still needs tests, input validation and a projection witness. Its net savings have not been measured. The observation excludes external argument setup and call instructions. Do not extrapolate the estimate to other feeds, arrivals, processors or release timing.
