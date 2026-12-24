# cat-christmas-bakery

[![make.fun · u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![rank](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/michealrunninghigh-glitch/cat-christmas-bakery/rank.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![reward](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/michealrunninghigh-glitch/cat-christmas-bakery/reward.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)

A square storybook illustration drawn by a pure-standard-library Python
program: at midnight, behind a CLOSED sign and a snowy window, an orange
tabby in a chef hat and apron is caught running the Christmas bakery alone —
one paw balancing a tray of gingerbread men, the other raised in a "shh",
ovens glowing with mince pies, flour paw prints across the counter, and two
mouse customers queueing below with a coin for tonight's gingerbread.

## Run it

```sh
python3 -P -s main.py
```

Writes a deterministic 1024x1024 PNG to `/output/entry.png`
(falling back to `./entry.png` when `/output` is not writable).
No third-party libraries: the scene is rasterised with filled shapes at
twice the final resolution and box-downsampled for anti-aliased edges,
then encoded as PNG with `zlib`/`struct`.
