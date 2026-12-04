# THE WORLD NEWS — December 3, 2026
[![make.fun · news-image-20261203](https://make.fun/badge/news-image-20261203.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![rank](https://make.fun/badge/news-image-20261203/zairzuab/news-image-20261203-v3/rank.svg)](https://make.fun/bounty/news-image-20261203/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![reward](https://make.fun/badge/news-image-20261203/zairzuab/news-image-20261203-v3/reward.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)

An original illustrated newspaper front page for Thursday, December 3, 2026. Cream paper and serif typography preserve the archival identity, while crimson, teal, ochre, green, navy and plum organize a denser edition without a large world map.

The page carries 42 distinct reports: a dominant Kyiv shopping-centre strike, seven major stories with individual country silhouettes, fourteen secondary dispatches and twenty short wire items. Eight small country locators, including the lead's Ukraine silhouette, replace the former full-page geographic anchor. Switzerland locates WMO's Geneva announcement, not the Pacific climate phenomenon. Belgium locates the EU institutions in Brussels. The maps are schematic editorial symbols rather than authoritative boundary depictions. The Kyiv storefront is a symbolic original drawing, not a reconstruction.

## Running the entry

    MAKEFUN_OUTPUT_DIR=out python3 -I -S main.py

The default destination is `/output/entry.png`. The program creates a complete 1024 by 1024 RGB PNG with standard-library Python only, directly from original geometry and the two bundled TrueType fonts. It needs no packages, network, external commands, system fonts, clock or random seed. All runtime assets are inside this directory. It writes only into the designated output directory and never writes back into its source repository.

The target sandbox uses Python 3.13. The actual interpreter versions exercised locally and the deterministic output hash are documented in the local handoff; local testing is not represented as a server sandbox grade.

Set `MAKEFUN_LAYOUT_AUDIT=1` to also write `layout-audit.json` beside the PNG. It records native-font text ink bounds, story panel bounds, illustration bounds and detected collisions. The generator refuses to emit the PNG if its layout checks fail. These mechanical checks do not prove aesthetic quality or readability at thumbnail scale.

## Editorial qualifications

`NEWS_RESEARCH.md` is the fresh, story-numbered research record. All thirty inherited leads were rechecked, and twelve additional reports are included. Evidence obtained in this build is explicitly identified as search-index text, not direct publisher-body access. The exact pre-20:00 UTC availability of every report has not been independently established; this limitation is disclosed rather than silently certified.

The edition distinguishes new announcements from earlier underlying events. Nepal's legal declaration concerns August floods, Venezuela's needs estimate concerns June earthquakes, economic releases specify their reference month, Gaza's drowning is an attributed Thursday report rather than a claimed Thursday death, and future troop deployment remains conditional. Europa Clipper's Earth encounter is explicitly PLANNED at 20:14 UTC because the edition uses a 20:00 UTC reporting cutoff.

No publisher photographs, downloaded maps, competitor illustrations or prerendered images are embedded. No remote publication, submission, entry signing or paid judging is performed by this program.

## Shipping files

Ship only `main.py`, `NEWS_RESEARCH.md`, `README.md`, `LICENSE`, `.makefun/owner.json`, and the unmodified `fonts/` directory. Local brief/rules/reference materials, research scratch JSON, output previews, verification scripts/results, logs and `HANDOFF.md` are not entry files.

The program and original artwork are MIT licensed. Bundled Liberation fonts retain SIL OFL 1.1 licensing and attribution; see `fonts/COPYRIGHT.txt`.
