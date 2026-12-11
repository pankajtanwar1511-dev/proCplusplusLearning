# F02 order-book

Grouped verbatim from 7 exchanges in 1 source chat(s):

- raw/2026-09-25_multicast_learning_continuation.md (7)

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #67 | lines 6974-7064 -->
## USER #67

okay.....best bid is 101 -> 300 ......best ask is 100 ->500 spread i don't know

## ASSISTANT

You're very close, but **bid/ask are reversed**. Let's fix the mental model first.

Given:

```text
BUY                         SELL
Price   Qty                 Price   Qty
100     500                 101     300
99      200                 102     400
98      700                 103     100
```

### Best bid

A buyer wants to buy at the **highest possible price**.

So:

```text
BUY
100 ← highest BUY price
99
98
```

Therefore:

**Best bid = 100 @ 500** ✅

### Best ask

A seller wants to sell at the **lowest possible price**.

So:

```text
SELL
101 ← lowest SELL price
102
103
```

Therefore:

**Best ask = 101 @ 300** ✅

### Spread

The spread is simply:

> **Best ask − Best bid**

So:

```text
101 - 100 = 1
```

**Spread = 1**

### Easy memory trick

```text
BUY  → highest price wins
SELL → lowest price wins
```

Or:

```text
Best Bid = highest BUY
Best Ask = lowest SELL
Spread   = Ask - Bid
```

### Interview question

Now suppose an incremental market-data update says:

```text
BUY 100 → quantity changes from 500 to 200
```

What should happen to the local order book?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #68 | lines 7065-7095 -->
## USER #68

if it changes to 500 -> 200 order book will ask for buy 100 -> 200

## ASSISTANT

Exactly. ✅

The local order book updates:

```text
Before:
BUY 100 → 500

Update:
BUY 100 → 200

After:
BUY 100 → 200
```

The important point is that the **update modifies the existing price level** rather than creating a new price level.

One more common case:

```text
BUY 100 → quantity 0
```

What should the order book do with the **100 price level**?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #69 | lines 7096-7146 -->
## USER #69

it will move to the next best ask

## ASSISTANT

Almost. The **price level at 100 is removed**, but we don't move to the next best **ask**.

We are updating the **BUY side**, so we look for the next best **bid**:

```text
Before:

BUY
100 → 500
99  → 200
98  → 700

Update:
100 → 0

After:

BUY
99  → 200   ← new best bid
98  → 700
```

The **best ask remains unchanged** because we didn't modify the sell side.

So remember:

> **If a price level's quantity becomes zero, remove that price level from the book. Then the next highest BUY becomes best bid, or the next lowest SELL becomes best ask.**

### Next question

Suppose we have:

```text
BUY                 SELL
100 → 500           101 → 300
99  → 200           102 → 400
98  → 700           103 → 100
```

A market-data update says:

**SELL 101 → quantity 0**

What are the new **best ask** and **spread**?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #70 | lines 7147-7193 -->
## USER #70

102 spread -> 2

## ASSISTANT

Correct. ✅

After removing:

```text
SELL 101 → 0
```

the book becomes:

```text
BUY                 SELL
100 → 500           102 → 400
99  → 200           103 → 100
98  → 700
```

So:

- **Best bid = 100**
- **Best ask = 102**
- **Spread = 102 − 100 = 2**

Good.

### Next: C++ data structure

For a real-time order book, we need to store price levels and quantities.

Suppose we have:

```text
Price → Quantity

100 → 500
99  → 200
98  → 700
```

If you were implementing this in C++, what STL container would you initially choose for the **BUY side**, and why?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #71 | lines 7194-7280 -->
## USER #71

I will choose vector with sufficient reserve size.....the if buy decrease we remove from the back, which is O(N) if new buy added we add push_back ...O(N) .....the access of particular index for example vector[100] is O(N).....this keep the cache warm as well.....

## ASSISTANT

Your **vector choice can be very good**, especially if the exchange has a **bounded/fixed price range** and you can map price → index. But there are a few complexity corrections.

### Your idea

If prices map directly to indices:

```text
price 98  → vector[index]
price 99  → vector[index]
price 100 → vector[index]
```

then you get:

- Random access → **O(1)**, not O(N)
- `push_back()` → **amortized O(1)**
- Pre-`reserve()` → avoids reallocations until capacity is exceeded
- Contiguous memory → **excellent cache locality**
- Predictable memory behavior → useful for low-latency systems

So this part:

> `vector[100]` is O(N)

needs correction:

**`vector[100]` is O(1)** because vector uses contiguous memory and calculates the address directly.

genui{"learning_viz":{"type_id":"BIG_O_TIME_COMPLEXITY"}}

### But there's an important order-book issue

A vector is attractive **if price → index is practical**.

For example:

```text
price = 100
index = price - MIN_PRICE
```

Then:

```text
vector[index].quantity
```

is extremely fast.

But suppose prices are:

```text
50000
50001
50002
...
90000
```

and only a few price levels are actually active.

A vector might waste a lot of memory.

Also, finding the **best bid/ask** isn't automatically solved just because we have a vector. You need a way to efficiently know which price level is currently the highest active bid / lowest active ask.

So in an interview, a strong answer would be:

> **"I'd consider a vector or flat contiguous structure if the price range is bounded and can be mapped efficiently to indices, because it gives O(1) access, excellent cache locality, and predictable allocations. If prices are sparse or unbounded, I'd consider an ordered structure such as `std::map` or a custom price-level structure."**

One more correction:

> "if buy decreases we remove from the back"

Not necessarily. Removing a price level depends on **where that price sits in your representation**. With a price-indexed vector, you would normally just set that level's quantity to zero rather than physically erase the element.

That avoids shifting elements.

### Next question

Why might a **`std::map`** be attractive for an order book despite its worse cache locality compared with a vector?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #72 | lines 7281-7306 -->
## USER #72

Sorry all were O(1) i am so sorry

## ASSISTANT

No need to apologize 😄. You had the right intuition; it was just the complexity labels that got mixed up.

For a vector:

| Operation | Complexity |
|---|---:|
| `v[i]` | **O(1)** |
| `push_back()` | **Amortized O(1)** |
| `reserve()` | Avoids reallocations up to capacity |
| Sequential traversal | **O(N)** |
| `erase()` in the middle | **O(N)** |

And your **cache-locality point was absolutely correct**. That's actually an important consideration for low-latency systems.

Let's continue.

### Question

Why might we choose **`std::map`** instead of a vector for an order book? What does `map` give us that a vector doesn't naturally provide?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #73 | lines 7307-7343 -->
## USER #73

Map will directly created of exact now of price key and also in sorted order.........Bound check is important and every operation is taking deterministic time logN... But the cache locality is poor if that doesn;t matter much then we can go with map

## ASSISTANT

Yes, **mostly correct**. 👍

One important refinement:

- `std::map` keeps price levels **sorted**.
- It naturally handles **sparse prices** — you only store prices that actually exist.
- Lookup/insert/erase are **O(log N)**.
- `begin()` / `rbegin()` give you the lowest/highest price efficiently.
- Cache locality is worse because nodes are separately allocated.
- The time is **bounded logarithmically**, but I would avoid calling it strictly *deterministic* in a low-latency sense because cache misses, allocations, etc. can still make actual latency vary.

So an interview-quality answer could be:

> “If the price range is bounded and dense, I’d consider a vector because of O(1) price lookup and excellent cache locality. If prices are sparse or the range is large, `std::map` is attractive because it maintains sorted price levels and gives O(log N) lookup, insertion, and deletion without wasting space on unused prices. The tradeoff is poorer cache locality and allocation overhead.”

### Next question — Order Gateway

Now let's move to the **order gateway**.

Imagine:

**Strategy → Xyzxyz → Order Gateway → Exchange**

The strategy wants to send:

> BUY 100 shares @ ¥100

**What do you think the order gateway's job is?**

Just explain in your own words first.

