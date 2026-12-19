# Whiskey tasting game ✈️🥃

A small party game for a whisky tasting, themed as "Pedro Airlines". Guests join on their phones by scanning a QR code, guess which flavours are in each dram, see the recommended food pairing, and compete on a live "departures board" leaderboard.

- Runs on one computer on the same Wi-Fi as the guests' phones
- Needs only Python 3 (standard library, nothing to install)
- Works on iPhone and Android browsers

## Start
```bash
python3 server.py
```
or on a Mac double-click `Start Pedro's Whisky Game.command`.

The host screen opens at `http://localhost:8000/host`. Guests scan the QR code shown there.
If macOS asks "Allow incoming network connections?", click **Allow**.

## During the tasting
1. **Pour dram N**: opens that dram on everyone's phone. Answers save automatically as guests tap.
2. **Close the gate & reveal**: locks answers, shows the right flavours and scores.
3. **Show the pairing**: shows the primary and secondary pairing and why they work.
4. After the last dram: **Announce the winner**.

Latecomers can join at any time: they get their own **catch-up flight** on their phone, starting from dram 1 at their own pace, then join the live game.

Tap any dram at the bottom of the host screen to (re)open it. Double-click a guest's name to remove them. **Reset game** (tap twice) clears everyone.

## Scoring
+1 per right flavour, −1 per wrong one, never below 0 for a single dram. Guests who leave early keep their points; missed drams count as 0.

## Customising
- `drams.json`: whiskies, order, correct flavours, decoys, fun facts and pairings.
- `static/photos/`: optional photos (`sedona.jpg`, `glasses.jpg`, `homealone.jpg`, `bucees.jpg`). They are not included in this repo; the game works without them.
- Game state is saved in `state.json`, so restarting the server keeps the scores.

QR codes use [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) by Kazuhiko Arase (MIT).

## License
MIT, see [LICENSE](LICENSE).
