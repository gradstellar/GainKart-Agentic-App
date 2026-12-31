# Run GainKart

Use this to start the app on the laptop and open it on your phone.

## Steps

1. Install (once).
   ```bash
   cd Agents-Innovation/GainKart && make install
   ```
2. Make your private profile (once), then put your real details in `data/profiles/me/`. Files already there are kept.
   ```bash
   make profile
   ```
3. Check the model hosts (laptop on VPN).
   ```bash
   make hosts
   ```
   Expected: `up · muse-glimmer` for at least one host. If none is up, run with `GAINKART_BACKEND=fake`.
4. Start the app.
   ```bash
   make playground                         # real model
   GAINKART_BACKEND=fake make playground   # no model, sample data
   ```
5. On the phone (same Wi-Fi): open `http://<laptop Wi-Fi IP>:8795`. Find the IP with
   `ipconfig getifaddr en0`. In Chrome/Safari use "Add to Home Screen" to install it.
6. Sunday flow: Basket tab → check the list → build the same cart in Blinkit, Zepto, Instamart → screenshot each
   cart (bill summary visible) → Pehelwan tab → add screenshots → Start dangal → Verdict.
7. Terminal only:
   ```bash
   uv run gainkart run shots/*.png     # your screenshots
   make sample                          # sample carts
   ```
