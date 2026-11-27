# Grind advice

The shot logger suggests grind changes from shot time. The coffee dial shows the advice on its post-shot screen, and the dashboard shows it as a chip on each shot and as a trend strip under Recent shots. Added 26/11/26 to do by hand what the GbS's Sync does with its motorised burrs, without chasing single shots unless they are far off.

## The rules (`logger/logger.py`, `ADVICE_*` constants)
- Shot time is pump on to pump off, against a 30 s target, with the part after the first drop scaled to the target yield (twice the dose). A choked shot stopped at 27 g or a gusher that ran to 50 g still counts. Shots of 10 s or less, shots whose dose missed the recipe by more than 0.5 g, and yields outside half to one and a half times the target are left out.
- **Trend** (the normal mode). Counting restarts at every grind change (a reading that moves 2 um or more), and the first shot after a change is left out because it still holds grounds from the old setting. It looks at the latest 9 counted shots and needs at least 6, about two mornings. It suggests a change when their median is at least 3 s off target and at least 3 in 4 of them are on that side: 2 um, or 4 um when the median is 5 s or more off. Slow means coarser (a bigger burr distance).
- **Big miss.** One shot 8 s or more off target gets a step at once and starts dial-in. Richard chose acting on one shot over waiting for a second.
- **Dial-in**, after a big miss or when the bag (brand, type, roast date) changes. Every shot is judged, the first after a change included, and gets a step sized to its miss until two in a row land within 2 s; then the trend mode starts counting afresh.
- Big-miss and dial-in steps correct about 60% of the miss (as the GbS does) at about 0.85 s per um, in 2 um notches from 2 to 8 um: a 4 s miss gives 2 um, 5 s gives 4 um, 8 s gives 6 um.
- The advice stands until the next shot. Tuning the constants needs only a logger redeploy, not a dial flash.

## Why these numbers
From the 62 shots between 08/11 and 26/11/26 with a measured grind:
- At a fixed grind and bag, time to 36 g had a spread (SD) of 2.9 s: 2.4 s between mornings and 1.6 s within one. The first shot of a morning was no slower on average (+0.2 s).
- Dose spread was 0.16 g, worth well under half a second.
- A micron of grind moved shot time by somewhere between 0.3 and 0.85 s; grind changes coincided with the bag ageing, so the data can't separate the two. A 2 um step is smaller than an ordinary day-to-day swing.
- Simulated with that noise and no real drift, a 2 s trend threshold prompts about once a week for nothing; 3 s, about once every two to three weeks, and still catches a real 3 s drift in about three mornings. One morning of evidence would prompt three to four times a week.
- Since April, 31 of 373 shots were 8 s or more off the recent norm; in 22 of them the next shot was off the same way, in 9 it was back to normal.
- Replayed over the 86 shots from 31/10/26 with a grind reading, the rules suggest 7 changes: a big miss on 13/11 (9.7 s fast, 6 um finer) and two dial-in steps after it, and 2 um finer from the trend on 23/11 and 24/11. Over the same days the grind reading changed 9 times.

## Where it goes
- Each index entry with a grind reading gets `grind_advice`, as it stood after that shot: `advice` (`hold`, `finer` or `coarser`), `mode` (`trend` or `dial-in`), `reason` (`trend`, `big miss` or `dial-in`), `grind_um`, `target_s`, `band_s` (3 s in trend, 2 s in dial-in), plus `step_um` and `to_um` for a change. Every shot that can be judged carries its `error_s`. Trend advice carries `shots`, `min_shots` and, with enough evidence, `median_error_s`; dial-in advice carries `streak` and `streak_needed`. For the dashboard's trend strip, each advice also has `counted` (the shot's time fed the advice) and `window_from`, the file of the first shot in the window it was judged on: since the last grind change in trend mode, rolling with the latest 9 counted shots, or since the big miss or new bag in dial-in.
- The dashboard's trend strip, under the Recent shots heading, draws the newest advice's window: one bar per shot, seconds off target with up as slow, dashed lines at ±`band_s` and a solid line at the median. Bars are green inside the lines, amber outside, red for the big miss; shots the advice left out (no grinder data, the first shot after a grind change) are outlined, with the reason on hover. The label gives the advice and the median, or how many shots are still needed, or the dial-in streak. The small bars on the heading line are still the puck-resistance trend.
- After each saved shot, on connect, and after a metadata edit or delete, the logger publishes the newest shot's advice, retained, to `coffee/grind/advice`, with that shot's `shot_id`. `advice` is `none` when the newest shot has no grind reading.
- The dial shows it after a shot, beside the time, only when `shot_id` matches the shot it just pulled: HOLD, `+6µm` for coarser (the grinder reading goes up) or `−6µm` for finer. The words don't fit inside the dial's ring. Otherwise it shows the time alone. While idle the dial keeps showing READY.
- The native subscriber (for the `coffee-pro` board) also writes `index.json` but doesn't compute `grind_advice`, so its writes would drop the dashboard chips until the logger next writes.
