# Avalanche Run: the current game

Since version 1.1.0 (December 2026) this folder is the source of the game, for both the
website and the Android app.

- `base/game.js` and `base/index.html` are the game exactly as made in the claude.ai
  artifact (version 1797378512-be7a). Newer game updates replace these two files.
- `add_ads.py` turns the base into what ships: it adds the AdMob rewarded ads
  ("watch ad to continue" and "double coins"), the UK/EU consent flow, the
  "Privacy choices" button and the version label shown in Settings.

Build it:

```
python -X utf8 game/add_ads.py game/base site release
```

The website deploy (`.github/workflows/deploy.yml`) runs exactly this. On the website
the ad code stays switched off, because ads only run inside the Android app.

For the Android app, copy the two output files into the Capacitor project's `www`
folder and run `npx cap sync android` (use `test` instead of `release` for a build with
Google's test ads).

The older `source/` folder (build.py and the 19 November snapshot) is kept for history
only; it doesn't contain anything newer than 1.0.
