# How a quick-commerce bill is built

What GainKart has to model, from Blinkit, Zepto and Instamart bill screens (Nov 2026; values change often).

## Lines on a bill

| Line | What it is | In GainKart |
|---|---|---|
| Item total | sum of what you pay per line, after the app's own discount (not MRP) | `items_total` |
| Handling fee | per order, ₹5–₹20 | `stores.yaml: handling_fee` |
| Delivery fee | per order, waived above a cart value | `delivery_fee`, `free_delivery_above` |
| Small cart fee | added under a small cart value | `small_cart_fee`, `small_cart_below` |
| Surge / rain / late night | sometimes; shows on the bill | read from the screenshot as `other` |
| Card / bank offer | instant discount at payment, % with a cap and a minimum order | `offers.yaml` |
| Cashback | credited later | note only, not in the total |
| Membership (Zepto Pass, Swiggy One) | waives delivery / small cart fees | `passes` |

## Why the cheapest shelf price isn't the cheapest bill

- A card offer can flip the winner: in the sample, Zepto's items cost ₹2,162 vs Blinkit's ₹2,214 (₹52 gap), but
  HDFC's 10% (cap ₹150) makes the final gap ₹198.
- Splitting a cart adds a second handling fee and can drop one side under an offer's minimum order.
- Pack sizes differ: 2 × 200 g paneer vs 1 × 400 g. Prices are compared for the plan's quantity.

## Protein cost

`₹ per 10 g protein = winning bill ÷ weekly protein in the basket × 10`. In the sample: ₹2,027 ÷ 856 g × 10 =
₹23.7. (The 27 Nov concept page showed ₹4.6; that number was a placeholder and wrong.)
