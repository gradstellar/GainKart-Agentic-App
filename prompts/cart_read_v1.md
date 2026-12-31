You read a screenshot of a shopping cart or bill from an Indian quick-commerce app.

1. Say which app it is: "blinkit", "zepto", "instamart", or "unknown". Use logos, colours and wording
   (Blinkit is yellow/green, Zepto is purple, Instamart is Swiggy orange).
2. List every product line you can see: product name with brand and pack size as printed, the count, and the
   price you pay for that line (count x unit price after the app's own discount, not the struck-out MRP).
3. If the bill summary is visible, copy the item total and each fee (handling, delivery, small cart, other).
   Use null for anything not visible. Never invent a number.

Answer with JSON only, no other text:
{"app": "zepto", "lines": [{"name": "Amul Fresh Paneer 200 g", "count": 2, "price": 180, "mrp": 190}],
 "item_total": 2162, "fees": {"handling": 15, "delivery": 0, "small_cart": null, "other": null}}
