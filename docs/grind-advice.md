# Grind advice

The shot logger suggests small grind changes from the trend in shot time. The coffee dial shows the advice on its post-shot screen, and the dashboard shows it as a chip on each shot. Added 26/11/26 to do by hand what the GbS's Sync does with its motorised burrs, but without chasing single shots.

## The rule (`logger/logger.py`, `ADVICE_*` constants)
- Shot time is pump on to pump off, against a 30 s target.
- Counting restarts at every grind change (a reading that moves 2 um or more) and every new bag (brand, type and roast date). The first shot after a grind change is left out, because it still holds grounds from the old setting.
- Shots of 10 s or less, shots whose dose missed the recipe by more than 0.5 g, and shots whose yield is more than 3 g from twice the dose are left out.
- It looks at the latest 9 counted shots and needs at least 6, about two mornings. It suggests a change when their median is at least 2 s off target and at least 3 in 4 of them are on that side: 2 um, or 4 um when the median is 5 s or more off. Slow means coarser (a bigger burr distance).
- The advice stands until the grind changes. Tuning the constants needs only a logger redeploy, not a dial flash.

## Why these numbers
From the 62 shots between 08/11 and 26/11/26 with a measured grind:
- At a fixed grind and bag, time to 36 g had a spread (SD) of 2.9 s: 2.4 s between mornings and 1.6 s within one. The first shot of a morning was no slower on average (+0.2 s).
- Dose spread was 0.16 g, worth well under half a second.
- A micron of grind moved shot time by somewhere between 0.3 and 0.85 s; grind changes coincided with the bag ageing, so the data can't separate the two. A 2 um step is smaller than an ordinary day-to-day swing.
- Replayed over those shots, the rule says 2 um finer on 10/11, coarser on 19/11 and finer on 23/11, where the grind reading changed 9 times.

## Where it goes
- Each index entry with a grind reading gets `grind_advice`, as it stood after that shot: `advice` (`hold`, `finer` or `coarser`), `grind_um`, `shots`, `target_s`, and when there is enough evidence `median_error_s`, plus `step_um` and `to_um` for a change.
- After each saved shot, on connect, and after a metadata edit or delete, the logger publishes the newest shot's advice, retained, to `coffee/grind/advice`, with that shot's `shot_id`. `advice` is `none` when the newest shot has no grind reading.
- The dial shows it after a shot only when `shot_id` matches the shot it just pulled; otherwise it shows the time alone. While idle the dial keeps showing READY.
- The native subscriber (for the `coffee-pro` board) also writes `index.json` but doesn't compute `grind_advice`, so its writes would drop the dashboard chips until the logger next writes.
