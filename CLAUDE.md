Richard's rules and preferences load from the brain (~/brain/LOAD.md); this file holds only what is specific to this repo.

# coffee-telemetry

Home-server stack capturing espresso shots (Mosquitto, shot-logger, native-subscriber, dashboard) plus grinder tooling. Deployed with `scripts/deploy-to-refuge.sh` (the copy in homelab `stacks/coffee` was removed 03/11/26). See README.md for architecture.

Read before touching the grinder or its sync:
- [docs/grinder-live-sync.md](docs/grinder-live-sync.md) — the 06:30-11:05 poll job, daily report, the two ESPHome boards.
- [docs/grinder-firmware-status.md](docs/grinder-firmware-status.md) — running image, what not to flash, what is unsafe (`/logs`), FRAM facts.
- [docs/grinder-reverse-engineering-notes.md](docs/grinder-reverse-engineering-notes.md) — traced GbW logic, menu levels, GbS/E64 comparison, GbS Sync algorithm.
- [docs/grind-advice.md](docs/grind-advice.md) — the trend rule behind the dial's and dashboard's grind advice, and why its numbers.
- Vendor firmware packages contain a Git token in `build_identification-*.json`: never use, repeat or publish them.
