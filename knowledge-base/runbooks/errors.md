# When something breaks

Use this when a run fails or a step says something odd.

## Failures seen so far

| Symptom | Cause | Fix |
|---|---|---|
| Basket says "Model is off, so I used your saved sample list" | no host answered, or `GAINKART_BACKEND=fake` | `make hosts`; check VPN; check `.env` |
| `ConnectTimeout` on your-model-host:8092 | host down or wrong port (seen 30 Nov) | the backend moves on to your-fallback-host; tell the host owner |
| "Could not read shot.png" | blurry, cropped or not a cart | screenshot with the prices and the bill summary visible |
| "couldn't tell which app this is" | logo/colours not in the shot | include the top of the cart screen |
| An app "is missing N item(s)" | item not added, out of stock, or a name the matcher didn't get | add it, or add an alias in the list |
| A card offer didn't apply | below minimum, wrong day, card switched off, kind is cashback | see the Offers tab and the why lines |
| Phone can't open the app | different Wi-Fi, or the Mac firewall | same Wi-Fi; allow Python in System Settings → Firewall |
| All screens shown at once | old CSS cached | reload; fixed on 30 Nov |
