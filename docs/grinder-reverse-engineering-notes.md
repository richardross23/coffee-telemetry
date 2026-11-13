# Grinder firmware: logic traced from the stock images

Moved from private session notes (13/11/26). All read-only analysis (nothing run on hardware unless stated). Verify offsets against the image before patching. Companion to `tools/grinder/firmware/REVERSE-ENGINEERING.md` and [grinder-firmware-status.md](grinder-firmware-status.md).

## GbW weighing, stop and self-correction (`HEM_NGFW300e`, traced 09/11/26)

ADC callback `0x080039F0`: raw load cell through box filters of 1111, 523 and 359 samples; grams = (x - cal0) * 1000 / (cal1 - cal0), with cal0/cal1 at `0x2400002C`/`0x24000030` loaded from settings zero/span. Noise: SD over a 1000-sample ring, averaged over 300 into S+0xD8; S+0xDC is that in 0.01 g. ADC sample rate unknown.

State block S = `0x24058F80` (S+0 state, S+0x54 ms in state, S+0x20 weight in 0.01 g, S+0x70 tare, S+0x90 net, S+0x74 line-fit value, S+0x40 target, S+0x44 correction, S+0x7C over-target count). Settings SET = `0x240593A0`.

States: 0x11 idle; 0x21 portafilter seen; 0x22-0x25 detection and new-portafilter capture (table `0x24059350`, saved at FRAM 0xB00); 0x42 ready; 0x82 weight grind; 0x83 time grind; 0x84/0x85 manual grind; 0x101 end of weight shot (left only once net <= 0, portafilter lifted); 0x102/0x103 end of time shot; 0x1002/0x1003 paused; 0x401-0x40F calibration. Jump tables at `0x08009EEC` and neighbours.

Flow: quiet check (S+0xDC < limit), tare (`0x08003948`), state 0x82. After SET+0xA8 (1000) samples a least-squares line through all samples since tare gives S+0x74. Stop when line and net weight both exceed target + correction for SET+0xAA (2000) samples. In 0x101, learning runs once on the first quiet reading within 5000 ms (skipped if net <= 0, or after a pause or add-on). Leaves 0x101 once start signal S+0xC is clear and S+0x54 > SET+0x48.

Quiet limit: GbW Resolution (SET+0x65) selects Low SET+0x8C (50), Medium SET+0x8A (20) or High SET+0x88 (5), in 0.01 g; factory 0 = Low. Dose Timeout (SET+0x44) only applies to pauses. Calibration averages SET+0xC4 (500) readings while noise < SET+0xC0 into SET+0xB8 (zero) and SET+0xBC (span); span and zero are never learned.

**Const. Overshot Comp.** (settings byte `0x240593A0+0xF4`, Off/0-100, default 4 at `0x24000448`): after a weight grind (`0x0800AE30`-`0x0800AF62`), with e = target - actual in 0.01 g and 2 <= |e| < 600, the per-recipe `adj` (`0x24059558+idx*16+0xC`, 1/1000 of 0.01 g) += e*1000/N (if adj was 0 it takes the whole error; Off uses N = |adj/(e*1000)|, min 1). Motor stop point = target + adj/1000 (`0x08004B46`). Not worth exposing: normal-period grinds (483) have median error 0.00 g and mean miss 0.17 g, so what is left is scatter. The shot log's weight keeps updating after learning takes its one reading (`0x0800AFC6`).

## GbW menu table

`add_row(this, menu, slot, id, level)` at `0x0804570C`; `register_row(this, id, kind, draw, click, ...)` at `0x08045628` (r1 = id, r3 = draw fn). Labels: 173 records of 5 language pointers at RAM `0x240007B8`, one accessor each.

Login levels (code at `0x0804A062`-`0x0804A0D8` only assigns 0-3): 0 none, 1 owner, 2 service, 3 manufacturer. **Level 5 is never assigned, so it means hidden from every login** (`REVERSE-ENGINEERING.md` wrongly says 5 = service). 17 rows are `flag ? level : 5` on bit 0 of settings-flash byte `0x081E0014` (presumably the weighing option; its value on Richard's grinder is unknown). When on: Portafilter Management and PF Allocation level 0; Load Cell/Calibrate 1; 3-Point Calibration, High/Medium/Low Prec. Dev., debug mode 2; Weight Min/Max/Inc, GbW Timeout, Weight Dec. Digits, Portafilter Min Weight, Portafilter Weight Overlap 3. Fixed: Const. Overshot Comp. (id 0x81) 2, GbW Resolution (id 0x2F) 5, Internal Presets row 1. Exposing a row is the same one-byte change as the `shotlog` patch. Before suggesting a hidden setting, check these levels and have Richard read out what the menu shows, because the flag cannot be read from the image. GbW Resolution sits in Internal Presets, which restarted the grinder on 09/11/26.

## GbS and E64 WS packages (read 09/11/26)

- GbS package `HEM-NG2-HMI-S01-V01.36-2.swu` (lists E64 TS/WS and E65/E80 T/W GbS): signed SWUpdate for STM32MP15x Linux, eMMC A/B slots, board `HEM-NG2-HMI-P01`, Qt/QML UI in an unstripped `libNgxUi.so`. It cannot run on the GbW's bare-metal STM32H7; features would need rewriting. It has AGSA (motorised burr drive), which the GbW firmware lacks. Its "Show Actual Weight" toggle is the idea behind our `actualdose` patch.
- E64 WS package `HEM-HSG-HMI-S01-V01.16-24.swu` (built 06/08/26, "E64 WS (HSG) family", covers E64 WS and TS): same software as the GbS on cheaper hardware (no fans, no motor NTC, no hardware clock, no humidity sensor; later boards use STM32MP151). Recipe types: 2 with Sync on, 3 off (GbS 4 and 5). "Show Actual Weight" is only visible on the NG2 family or dev builds, so a release E64 WS cannot turn off `Grinding.Gbw.SnapWeightToTarget` (default on). Dial-in burr suggestion = slope x yield + roast offset of +/-20 um (slopes 3.5 E64, 4 E65, 6 E80 um/g).
- Weighing is the same code as the GbS (`GrindController::processAdcValue`, addresses differ); only tuning differs (`MachineConfig::reset`): E64 averages 0.08 s and fits a line over 1.2 s, E65/E80 GbS 0.13 s and 0.8 s. Slope limits 0.8/0.2/0.1 g/s over 0.2 s for Low/Medium/High resolution, no-flow failure below 1 g/s for 2 s, settle wait 1 s before and 2 s after.
- Stop logic vs the GbW: GbS/E64 stop weight = start + target - overshoot; it predicts when the fitted line reaches it and re-arms a hardware one-shot timer every 50 ms, so the timer cuts the motor. The GbW stops in software when line and net weight both pass target + correction. Overshoot there is one grinder-wide value (`Grinding.OvershootWeight`), a moving average of final settled weight minus weight at the stop, 10% per grind (unsettled or negative results skipped). The GbW learns per recipe from the target error, 1/4 per shot by default.
- **Warning:** `build_identification-*.json` in both packages contains a vendor Git token. Never use or repeat it, and never publish those files or the `.swu` packages.
