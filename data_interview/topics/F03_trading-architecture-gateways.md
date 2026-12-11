# F03 trading-architecture-gateways

Grouped verbatim from 17 exchanges in 4 source chat(s):

- raw/2026-09-09_string_view_modification.md (9)
- raw/2026-09-18_xyzxyz_quant_interview_preparation.md (1)
- raw/2026-09-25_continue_day_5_interview_practice.md (3)
- raw/2026-09-25_multicast_learning_continuation.md (4)

<!-- source: raw/2026-09-09_string_view_modification.md | USER #5 | lines 392-923 -->
## USER #5

Also,
Tell me about exchange server connecting with gate way vendors load balancing, simple way UPD TCP etc...

## ASSISTANT

Yes. This sounds like the **exchange server / gateway connectivity architecture** question from a trading-system interview. Let's build the mental model from zero, without making it overly complicated.

Think of it as:

```text
                 Exchange
                    │
             Exchange Gateway
                    │
          ┌─────────┴─────────┐
          │                   │
      TCP/UDP              TCP/UDP
          │                   │
     Your Gateway 1       Your Gateway 2
          │                   │
          └─────────┬─────────┘
                    │
              Trading System
              / Order Engine
```

But in real low-latency trading, there are usually **separate connections for market data and order traffic**.

---

# 1. What is the "gateway"?

Suppose you're trading on an exchange.

Your application doesn't normally directly implement all the exchange-specific protocol details.

You have a **gateway process/module** that talks to the exchange.

For example:

```text
Trading Strategy
       │
       │ "Buy 100 shares"
       ↓
Order Gateway
       │
       │ Exchange-specific protocol
       ↓
Exchange
```

The gateway translates your internal order representation into whatever protocol the exchange expects.

For example:

```cpp
Order
{
    symbol = "AAPL"
    quantity = 100
    price = 200
    side = BUY
}
```

might become an exchange-specific binary message.

---

# 2. TCP vs UDP — very important

This is one of the things I'd expect an interviewer to ask.

## TCP

TCP gives you:

- reliable delivery
- ordered delivery
- retransmission
- connection-oriented communication

So:

```text
Sender                         Receiver

  DATA ─────────────────────────→
       ←──────────────── ACK

  DATA ─────────────────────────→
       ←──────────────── ACK
```

If something gets lost:

```text
DATA #1 ───────→
DATA #2 ──X     lost

DATA #3 ───────→

        TCP retransmits #2
```

This is convenient, but there is overhead.

---

# 3. Why would trading systems use UDP?

Market data can be **huge**.

Imagine the exchange sends:

```text
10 million
20 million
50 million
100 million
```

market-data updates per second during extreme activity.

You don't necessarily want TCP's reliability mechanism sitting in the middle of every packet.

UDP is:

- connectionless
- no retransmission
- no ordering guarantee
- very lightweight

So the exchange can blast market data:

```text
Exchange
   │
   ├── UDP packet #100
   ├── UDP packet #101
   ├── UDP packet #102
   ├── UDP packet #103
   └── UDP packet #104
          ↓
       Gateway
```

Very fast.

But now **your application has to handle packet loss / sequencing / recovery**.

---

# 4. Market data vs orders

This distinction is extremely important.

A simplified architecture:

```text
                   EXCHANGE
                  /        \
                 /          \
        Market Data        Order Entry
             │                  │
            UDP                TCP
             │                  │
             ↓                  ↓
      Market Data GW       Order GW
             │                  │
             └────────┬─────────┘
                      ↓
                Trading Engine
```

### Market data

Usually optimized for:

> **maximum throughput + minimum latency**

UDP multicast is commonly used.

For example:

```text
Exchange
    │
    │ UDP multicast
    ↓
┌───────────┬───────────┬───────────┐
│ Gateway A │ Gateway B │ Gateway C │
└───────────┴───────────┴───────────┘
```

Multiple receivers can receive the same stream.

### Order entry

Here reliability is extremely important.

You don't want:

```text
BUY 100 AAPL
```

to disappear silently.

So order-entry protocols commonly use **TCP or another reliable/session-oriented transport**, depending on the exchange/protocol.

---

# 5. What does load balancing mean here?

This is where trading architecture becomes interesting.

Suppose you have:

```text
                Exchange
                   │
        ┌──────────┼──────────┐
        ↓          ↓          ↓
     Gateway 1  Gateway 2  Gateway 3
```

You might think:

> "I'll put a normal load balancer in front and distribute traffic."

But **low-latency trading doesn't necessarily work like a normal web application**.

For example, you don't necessarily want:

```text
Client
  ↓
Load Balancer
  ↓
Gateway 1 / Gateway 2 / Gateway 3
```

because an extra network hop can add latency and jitter.

Instead, you can have **active/standby gateways** or carefully partition traffic.

---

# 6. Active/standby

A common reliability model is:

```text
             Exchange
                 │
          ┌──────┴──────┐
          ↓             ↓
      Gateway A      Gateway B
       ACTIVE         STANDBY
          │
          ↓
      Order Engine
```

Gateway A is handling traffic.

Gateway B is ready to take over.

If A dies:

```text
Gateway A ❌

Gateway B
   ↓
takes over
```

This is primarily **high availability**, not traditional load balancing.

---

# 7. Multiple gateways for load distribution

You can also partition work:

```text
                     Exchange
                         │
        ┌────────────────┼────────────────┐
        ↓                ↓                ↓
    Gateway A         Gateway B         Gateway C
     A-M symbols       N-Z symbols       Other
```

Or:

```text
Gateway A → Exchange connection 1
Gateway B → Exchange connection 2
```

The exact design depends heavily on the exchange protocol and whether the exchange permits multiple sessions.

---

# 8. UDP multicast is particularly important

This is a great interview topic.

Imagine the exchange has market data:

```text
             Exchange
                 │
           UDP multicast
                 │
        ┌────────┼────────┐
        ↓        ↓        ↓
      GW-A     GW-B     GW-C
```

The exchange sends **one multicast stream**.

Multiple gateways subscribe.

This is different from sending three separate unicast streams.

Conceptually:

```text
Unicast:

Exchange ───→ GW-A
Exchange ───→ GW-B
Exchange ───→ GW-C

3 copies


Multicast:

             ┌──→ GW-A
Exchange ────┼──→ GW-B
             └──→ GW-C

one logical transmission
```

---

# 9. But UDP can lose packets

Suppose:

```text
1001
1002
1003
1004
1005
```

Your gateway receives:

```text
1001
1002
1004
1005
```

It knows:

```text
1003 is missing
```

because packets/messages usually have a **sequence number**.

Then the gateway can request/recover the missing data using the exchange's recovery mechanism, depending on the protocol.

So you often get:

```text
UDP multicast
      │
      ↓
Sequence checking
      │
      ├── complete → process
      │
      └── gap detected
              │
              ↓
        recovery mechanism
```

This is a very important concept.

---

# 10. Where does the "exchange server" fit?

Be careful with terminology.

Usually there isn't necessarily an "exchange server" sitting inside your system.

Think:

```text
                    EXCHANGE
                ┌───────────────┐
                │ Matching      │
                │ Engine        │
                │ Market Data    │
                └───────┬───────┘
                        │
              Network / Protocol
                        │
              ┌─────────┴─────────┐
              ↓                   ↓
       Market Data GW        Order Gateway
              │                   │
              └─────────┬─────────┘
                        ↓
                  Trading Engine
                        ↓
                    Strategy
```

The **matching engine** is on the exchange side.

Your gateway is the boundary between your trading system and the exchange.

---

# 11. The low-latency concern

Since you're interviewing for C++/trading roles, this is probably the part I'd emphasize.

A normal web architecture might optimize:

```text
correctness + scalability
```

A trading system often cares intensely about:

```text
latency
+
latency consistency (jitter)
+
throughput
+
reliability
```

So instead of:

```text
Application
   ↓
TCP
   ↓
Load balancer
   ↓
Gateway
   ↓
Exchange
```

you may see designs closer to:

```text
Strategy
   │
   ↓
Order Engine
   │
   ↓
Gateway
   │
   ↓
NIC
   │
   ↓
Exchange
```

with:

- CPU affinity
- core pinning
- lock-free queues where appropriate
- preallocated memory
- minimal allocations
- busy polling in some components
- kernel/network tuning
- careful NUMA placement
- batching where appropriate
- multicast for market data

---

# 12. If he asks "What protocol would you use?"

Don't answer simply:

> "TCP."

A better answer is:

> "It depends on the traffic. For market data, UDP multicast is commonly used because we prioritize throughput and low latency, while handling sequencing and packet recovery at the application/protocol level. For order entry, reliability and ordered delivery are much more important, so a reliable session such as TCP is commonly used, depending on the exchange's protocol."

That's a **much stronger interview answer**.

And if he asks:

> "Why not TCP for market data?"

You say:

> "TCP provides reliability through acknowledgements, ordering and retransmissions, but those mechanisms can introduce latency and head-of-line blocking. For high-volume market data, UDP multicast allows the exchange to distribute data efficiently with lower protocol overhead, while the trading system handles sequence gaps and recovery separately."

That's exactly the kind of answer I'd prepare for a **C++ low-latency/trading interview**.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #8 | lines 1515-1918 -->
## USER #8

as we were discussing on exchange gateway tcp udp load balancer and other design first thing first lets start will just the overall components comes into picture

## ASSISTANT

Yes. Let's **not jump into TCP/UDP yet**. First build the overall picture of an **exchange connectivity / gateway system**.

For an interview, I would start with these components:

```text
                    ┌──────────────────────┐
                    │       EXCHANGE       │
                    │                      │
                    │  Matching Engine     │
                    │  Market Data Engine  │
                    └──────────┬───────────┘
                               │
                    Exchange Network
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
             ▼                                   ▼
      Market Data Feed                     Order Gateway
      (Exchange → You)                    (You → Exchange)
             │                                   │
             │                                   │
      ┌──────▼──────┐                     ┌──────▼──────┐
      │ Market Data │                     │   Gateway   │
      │   Gateway   │                     │   / FIX GW  │
      └──────┬──────┘                     └──────┬──────┘
             │                                   │
             └────────────────┬──────────────────┘
                              ▼
                     ┌────────────────┐
                     │ Trading Engine │
                     │ / Order Manager│
                     └───────┬────────┘
                             │
                             ▼
                       Trading Strategy
```

That's the **basic architecture**.

Now let's add the components an interviewer may expect.

---

## 1. Exchange

The external exchange has things like:

```text
Exchange
├── Matching Engine
├── Market Data Publisher
└── Order Entry Interface
```

The **matching engine** matches buy/sell orders.

The exchange publishes market data such as:

```text
BUY 100 @ 100.10
SELL 200 @ 100.20
```

and accepts your orders:

```text
BUY 100 @ 100.10
```

---

## 2. Exchange Gateway

This is the most important component on **your side**.

```text
                 Your System
                     │
                     ▼
             ┌───────────────┐
             │ Exchange GW   │
             └───────┬───────┘
                     │
                     ▼
                  Exchange
```

The gateway handles exchange-specific communication.

For example, internally your application might have:

```cpp
Order order;
```

while the exchange expects a specific binary/FIX protocol.

The gateway converts:

```text
Internal Order
      ↓
Exchange-specific message
      ↓
Network
```

And incoming exchange messages go the other direction:

```text
Exchange message
      ↓
Gateway parses it
      ↓
Internal representation
      ↓
Trading system
```

---

## 3. Market Data Gateway

I'd usually separate this conceptually from order entry.

```text
Exchange
   │
   │ Market Data
   ▼
Market Data Gateway
   │
   ▼
Order Book / Market Data Handler
   │
   ▼
Trading Strategy
```

It receives:

- trades
- bid/ask
- order-book updates
- market status
- sequence numbers

etc.

---

## 4. Order Gateway

This handles **outgoing orders and incoming acknowledgements/executions**.

```text
Trading Strategy
       │
       │ BUY 100
       ▼
 Order Gateway
       │
       ▼
    Exchange
       │
       │ ACK / Fill / Reject
       ▼
 Order Gateway
       │
       ▼
Trading System
```

---

# 5. Load Balancer

Now we introduce the component you asked about earlier.

You might have multiple gateways:

```text
                 Trading Engine
                       │
                 ┌─────▼─────┐
                 │   Load    │
                 │ Balancer  │
                 └─────┬─────┘
                       │
             ┌─────────┼─────────┐
             ▼         ▼         ▼
          GW-1       GW-2       GW-3
             │         │         │
             └─────────┼─────────┘
                       ▼
                    Exchange
```

But **don't assume a traditional load balancer is always appropriate**.

In low-latency trading, an extra LB hop can hurt latency.

We need to decide:

- active/active?
- active/standby?
- connection-based distribution?
- symbol partitioning?
- exchange session constraints?
- hardware/network load balancing?

We'll discuss that separately.

---

# 6. Risk Management

A real trading system generally needs a risk layer **before sending orders to the exchange**.

```text
Strategy
   │
   ▼
Risk Manager
   │
   ├── position limit
   ├── order quantity limit
   ├── price checks
   ├── exposure
   └── kill switch
   │
   ▼
Order Gateway
```

For example:

```text
Strategy says:

BUY 1,000,000 shares
```

Risk manager:

```text
❌ Maximum allowed = 100,000
```

Order never reaches the exchange.

---

# 7. Order Manager

The Order Manager tracks the lifecycle of an order.

```text
NEW
 ↓
SENT
 ↓
ACKNOWLEDGED
 ↓
PARTIALLY FILLED
 ↓
FILLED
```

or:

```text
NEW
 ↓
SENT
 ↓
REJECTED
```

This becomes important when we discuss **TCP disconnects, retries, duplicate orders, sequence numbers, recovery**, etc.

---

# 8. Persistence / Recovery

You need some way to recover state after a failure.

Conceptually:

```text
Trading System
      │
      ├──────────────→ Journal / Log
      │
      └──────────────→ State Store
```

For example:

```text
Orders
Positions
Sequence numbers
Execution state
```

But in low-latency systems, you don't necessarily put a database operation on the critical path for every message.

That's another design discussion.

---

# 9. Monitoring

Finally:

```text
                 Monitoring
                     ▲
                     │
        ┌────────────┼─────────────┐
        │            │             │
      GW-1          GW-2          GW-3
```

Monitoring things like:

- latency
- packet loss
- connection status
- CPU
- memory
- queue depth
- order rejects
- market-data gaps
- gateway health

---

# Overall picture

So I'd keep this **mental diagram** for your interview:

```text
                         EXCHANGE
                    ┌─────────────────┐
                    │ Matching Engine │
                    │ Market Data     │
                    └───────┬─────────┘
                            │
                   Exchange Connectivity
                            │
              ┌─────────────┴─────────────┐
              │                           │
              ▼                           ▼
       Market Data GW              Order Gateway
              │                           ▲
              │                           │
              ▼                           │
         Order Book                 Risk Manager
              │                           ▲
              ▼                           │
          Strategy ───────────────→ Order Manager
                                          │
                                          ▼
                                      Orders
                                          │
                                      Exchange


             ┌──────────────────────────────┐
             │ Monitoring / Logging /        │
             │ Recovery / HA infrastructure  │
             └──────────────────────────────┘
```

### The components I'd learn in this order

**1. Exchange & matching engine**  
↓  
**2. Market-data gateway**  
↓  
**3. Order gateway**  
↓  
**4. TCP vs UDP**  
↓  
**5. Multiple gateways + load balancing**  
↓  
**6. Active/standby & failover**  
↓  
**7. Sequence numbers + packet recovery**  
↓  
**8. Order lifecycle / risk management**  
↓  
**9. Low-latency C++ design** — threads, queues, memory, CPU affinity, cache, etc.

For your interview, **don't try to memorize a giant architecture**. First understand these components and **the direction of data between them**. Then TCP/UDP and load balancing will become much easier.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #9 | lines 1919-2424 -->
## USER #9

let’s start with details, I will be giving interview for xyzxyz in Japan, where things fits here and in simple term like stock market and other first try to explain me whats the process

## ASSISTANT

Exactly. Since this is for your **Xyzxyz Japan interview**, let's first understand the **business process in very simple stock-market terms**. Don't worry about TCP/UDP, load balancers, threads, etc. yet.

Xyzxyz is a major securities firm and its businesses include equities, fixed income, electronic trading, and execution services. Xyzxyz also says electronic trading is used to execute trades faster and with fewer resources. citeturn0search15turn0search16

## 1. First: What are we actually trying to do?

Imagine **you are a customer of Xyzxyz**.

You want to buy:

> 100 shares of Toyota at ¥3,000.

You don't directly connect to the Tokyo Stock Exchange yourself.

Instead:

```text
YOU
 │
 │ "Buy 100 Toyota @ ¥3,000"
 ↓
XYZXYZ
 │
 ↓
STOCK EXCHANGE
```

That's the fundamental idea.

---

# 2. What is the stock exchange?

Think of the exchange as a huge marketplace.

For Japanese stocks, one important venue is the **Tokyo Stock Exchange (TSE)**.

There are many buyers and sellers.

For example:

```text
BUYERS                 SELLERS

¥2,998   500            ¥3,001   200
¥2,999   300            ¥3,002   400
¥3,000   100            ¥3,003   500
```

This is essentially the **order book**.

Someone says:

> "I am willing to buy 100 shares for ¥3,000."

Someone else says:

> "I am willing to sell 100 shares for ¥3,000."

The exchange's **matching engine** matches them.

```text
BUY                         SELL

Buy 100 @ ¥3,000  ───────→  Sell 100 @ ¥3,000
                    MATCH
                      ↓
                   TRADE!
```

That's the core purpose of the exchange.

---

# 3. Where does Xyzxyz come into this?

Suppose you are an institutional customer of Xyzxyz.

You tell Xyzxyz:

```text
BUY
Toyota
100 shares
¥3,000
```

Xyzxyz has a trading system that eventually sends that order toward the exchange.

Very simplified:

```text
             XYZXYZ
        ┌────────────────┐
        │ Trading System │
        └───────┬────────┘
                │
                │ Order
                ↓
        ┌────────────────┐
        │ Order Gateway  │
        └───────┬────────┘
                │
                │ Network
                ↓
        ┌────────────────┐
        │     TSE        │
        │ Matching Engine│
        └────────────────┘
```

**This gateway is one of the things you're preparing for.**

---

# 4. But there is another direction: market data

Now imagine thousands of people are trading Toyota.

The exchange needs to tell participants what is happening.

For example:

```text
Toyota
Best Bid: ¥2,999
Best Ask: ¥3,000

Trade:
100 shares @ ¥3,000
```

The exchange sends this information to Xyzxyz.

```text
             TSE
              │
              │ Market Data
              ↓
       ┌───────────────┐
       │ Xyzxyz Market │
       │ Data Gateway  │
       └───────┬───────┘
               │
               ↓
        Trading System
               │
               ↓
           Strategy
```

So there are **two fundamentally different flows**.

---

# 5. The two flows — memorize this

### FLOW A: Orders

```text
YOU / STRATEGY
      │
      │ BUY / SELL
      ↓
XYZXYZ
      │
      ↓
GATEWAY
      │
      ↓
EXCHANGE
```

**Direction: YOU → EXCHANGE**

---

### FLOW B: Market data

```text
EXCHANGE
    │
    │ prices / trades / order book
    ↓
XYZXYZ GATEWAY
    │
    ↓
TRADING SYSTEM
    │
    ↓
STRATEGY
```

**Direction: EXCHANGE → YOU**

This distinction is extremely important.

---

# 6. Now imagine a real trading day

Let's walk through one complete example.

Toyota currently has:

```text
Bid = ¥2,999
Ask = ¥3,000
```

A strategy running at Xyzxyz sees this market data.

```text
Exchange
   │
   │ "Toyota: bid 2999, ask 3000"
   ↓
Xyzxyz Market Data Gateway
   ↓
Trading Strategy
```

The strategy decides:

> "I want to buy 100 shares at ¥3,000."

So:

```text
Strategy
   │
   │ BUY 100 @ 3000
   ↓
Order Manager
   ↓
Risk Check
   ↓
Order Gateway
   ↓
Exchange
```

The exchange receives the order.

Its matching engine checks the order book.

If there is a seller at ¥3,000:

```text
BUY 100 @ 3000
       +
SELL 100 @ 3000
       ↓
     MATCH
       ↓
     TRADE
```

The exchange then sends information back.

```text
Exchange
   │
   ├── Order ACK
   │
   └── Execution / Fill
          ↓
      Xyzxyz Gateway
          ↓
      Order Manager
          ↓
       Strategy
```

That's the complete basic lifecycle.

---

# 7. Now where does UDP/TCP enter?

**Only after you understand the above.**

The network connection between Xyzxyz and the exchange has to use some communication protocol.

Conceptually:

```text
Xyzxyz Gateway
       │
       │ Network protocol
       ↓
Exchange
```

Depending on the particular exchange interface and data type, you may encounter:

```text
TCP
UDP / multicast
FIX
Exchange-specific binary protocols
```

Don't mix these concepts.

For example:

**FIX** describes a financial messaging protocol.

**TCP** describes a transport protocol.

So you can conceptually have:

```text
Application message
       ↓
FIX
       ↓
TCP
       ↓
IP
       ↓
Ethernet
```

Or market-data systems may use an exchange-specific binary protocol over UDP/multicast.

---

# 8. Why would market data be different?

Imagine the exchange sends:

```text
10:00:00.001  Toyota 3000
10:00:00.002  Toyota 3001
10:00:00.003  Toyota 3002
10:00:00.004  Toyota 3001
10:00:00.005  Toyota 3003
...
```

There can be an enormous amount of data.

The exchange wants to distribute this information to many participants.

That's where **UDP multicast** becomes useful in many market-data architectures:

```text
                     EXCHANGE
                        │
                 UDP multicast
                        │
              ┌─────────┼─────────┐
              ↓         ↓         ↓
           Xyzxyz-A  Xyzxyz-B  Xyzxyz-C
```

One stream can be received by multiple participants.

But UDP doesn't guarantee delivery, so the market-data protocol normally has mechanisms such as **sequence numbers and recovery**.

For example:

```text
1001
1002
1003
1005  ← gap!
```

The gateway knows:

> "I missed 1004."

Then it uses the appropriate recovery mechanism.

---

# 9. Why might orders use TCP?

Now imagine your order:

```text
BUY 100 Toyota
```

You don't want the message silently disappearing.

For order-entry systems, reliable, ordered communication is very important, so TCP or another reliable session protocol may be used depending on the exchange interface.

So your interview mental model can be:

```text
              EXCHANGE
                 │
       ┌─────────┴─────────┐
       │                   │
       │                   │
 Market Data           Order Entry
       │                   │
       ↓                   ↑
   UDP/multicast          TCP
       │                   │
       ↓                   ↑
Market Data GW        Order Gateway
       │                   │
       └─────────┬─────────┘
                 ↓
           Trading System
```

**But don't say "market data always uses UDP and orders always use TCP."**

Say:

> "The exact protocol depends on the exchange interface, but commonly market data uses UDP multicast or another low-latency feed, while order entry uses a reliable session such as TCP."

That's safer and more technically accurate.

---

# 10. And finally: where does your C++ job fit?

This is probably the most important connection for **your Xyzxyz C++ interview**.

You are not necessarily being interviewed to explain how to buy Toyota.

They're interested in how you would **build the software that makes this communication fast, reliable and correct.**

So eventually you'll be thinking about:

```text
                    EXCHANGE
                        │
                 Network packets
                        │
                        ▼
              ┌─────────────────┐
              │ Exchange Gateway│
              │                 │
              │ C++             │
              │ TCP / UDP       │
              │ Parsing         │
              │ Sequencing      │
              │ Recovery        │
              └────────┬────────┘
                       │
                 Internal queue
                       │
                       ▼
              ┌─────────────────┐
              │ Trading System  │
              └────────┬────────┘
                       │
                       ▼
                   Strategy
```

And **then** we can ask the interesting C++ questions:

- How many threads?
- How do we avoid unnecessary copies?
- Mutex or lock-free queue?
- How do we handle multiple gateways?
- How do we load balance?
- What happens if Gateway 1 dies?
- How do we detect packet loss?
- How do we recover?
- How do we maintain order?
- How do we minimize latency?
- How do we prevent duplicate orders?
- Where do atomics fit?
- How does CPU cache affect this?

Those are the areas where your **C++/multithreading background** becomes directly relevant.

### For now, remember just this picture:

```text
                    STOCK EXCHANGE
                         │
             ┌───────────┴───────────┐
             │                       │
       MARKET DATA               ORDERS
       Exchange → Xyzxyz          Xyzxyz → Exchange
             │                       │
             ↓                       ↑
      Market Data GW           Order Gateway
             │                       │
             └───────────┬───────────┘
                         ↓
                  XYZXYZ TRADING
                     SYSTEM
                         ↓
                     STRATEGY
```

**Next, I would take just ONE part — the Order Gateway — and walk through exactly what happens to `BUY 100 Toyota @ ¥3,000`, from the strategy all the way to the exchange and back.** That's the best foundation before we touch load balancing or TCP/UDP.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #10 | lines 2425-2428 -->
## USER #10

i want to understnd where gateway exactly lying the the diagram and how many and also where is xyzxyz. what is trading system here.  the great way is to use one more company like xyzxyz and make a proper image diagram for both data and order with at least 2 companies

<!-- source: raw/2026-09-09_string_view_modification.md | USER #11 | lines 2429-2611 -->
## USER #11

okay now dont draw the image i understaood the basic. now the user is using xyzxyz application to place order and see market data right or is it something else?

## ASSISTANT

Yes — **that is one possible scenario**, but let's make an important distinction because this is exactly where the architecture can become confusing.

When you say **"the user is using a Xyzxyz application"**, there can be different types of users.

### Scenario 1: Normal retail/institutional customer using Xyzxyz's trading interface

For example, a customer uses a Xyzxyz trading application:

```text
Customer
   │
   │ Buy Toyota
   ▼
Xyzxyz Trading Application
   │
   ▼
Xyzxyz Backend
   │
   ▼
Order Management / Risk
   │
   ▼
Order Gateway
   │
   ▼
Stock Exchange
```

And market data comes back:

```text
Stock Exchange
      │
      │ Market Data
      ▼
Xyzxyz Market Data Gateway
      │
      ▼
Xyzxyz Backend
      │
      ▼
Xyzxyz Application
      │
      ▼
Customer sees:

Toyota
Bid: 2999
Ask: 3000
```

So **yes**, the customer can use a Xyzxyz application to:

- see prices / market data
- place buy/sell orders
- see order status
- see executions

---

# But here's the important part for your interview

The **Xyzxyz application itself is NOT necessarily the "Trading System"** we were talking about.

Think of three different layers:

```text
                 CUSTOMER
                    │
                    ▼
          ┌───────────────────┐
          │ Xyzxyz Frontend   │
          │ / Trading App     │
          └─────────┬─────────┘
                    │
                    ▼
          ┌───────────────────┐
          │ Xyzxyz Trading    │
          │ Backend/System     │
          └─────────┬─────────┘
                    │
              ┌─────┴─────┐
              ▼           ▼
        Market Data    Order Gateway
          Gateway          │
              ▲             │
              │             ▼
              └──────── EXCHANGE
```

The **frontend** is what the customer sees.

The **trading backend** is where the important processing happens.

The **gateway** is the boundary between Xyzxyz's internal system and the exchange.

---

# And there is another important scenario

Since you're interviewing for a **C++ role at Xyzxyz**, the system they're discussing may actually be an **electronic trading / algorithmic trading system**, rather than a normal customer application.

In that case, there might be **no human clicking "Buy" at all**.

For example:

```text
Market Data
     │
     ▼
Market Data Gateway
     │
     ▼
Trading System
     │
     ▼
Algorithm / Strategy
     │
     │ decides BUY
     ▼
Risk Checks
     │
     ▼
Order Gateway
     │
     ▼
Exchange
```

The strategy might automatically decide:

> "Toyota price moved from ¥3,000 to ¥3,005. Execute a buy."

And send the order in microseconds/milliseconds.

This is much closer to the kind of architecture where **C++, low latency, TCP/UDP, memory, threading, CPU cache, queues, etc.** become important.

---

## So remember this distinction

**Customer application:**

```text
Human
 ↓
Xyzxyz App
 ↓
Xyzxyz Backend
 ↓
Gateway
 ↓
Exchange
```

**Electronic/algorithmic trading:**

```text
Market Data
 ↓
Market Data Gateway
 ↓
Trading Algorithm
 ↓
Risk
 ↓
Order Gateway
 ↓
Exchange
```

Both are valid Xyzxyz-related architectures.

For **your interview**, when the interviewer says **"exchange gateway"**, I'd assume we're talking primarily about the **second architecture** unless they specifically mention a customer-facing application.

And one more important correction to our earlier diagram: **the gateway doesn't have to be a single box or a single process.** A firm can have multiple gateway instances/connections for redundancy, capacity, different exchanges, different sessions, etc. That's where your upcoming **load-balancing + failover** question comes in.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #12 | lines 2612-3250 -->
## USER #12

okay let’s talk about gateway with regards to market data. in all way but first at high level their purpose and things

## ASSISTANT

Yes. Let's focus **only on the Market Data Gateway** for now, and keep it high-level. We can later go deep into UDP, multicast, sequence numbers, threads, memory, load balancing, etc.

The most important mental model is:

> **Market Data Gateway is the component that receives raw market information from an exchange, understands it, validates it, and makes it available to Xyzxyz's internal trading systems in a useful internal format.**

---

# 1. First, what problem does the gateway solve?

Suppose the exchange is sending information like:

```text
Toyota:
Bid  = ¥2,999
Ask  = ¥3,000

Trade:
100 shares @ ¥3,000
```

But the exchange doesn't necessarily send this as a nice C++ object.

It may send **network packets containing an exchange-specific binary protocol**.

So:

```text
                    EXCHANGE
                       │
                       │ raw network packets
                       ↓
             ┌─────────────────────┐
             │ Market Data Gateway │
             └──────────┬──────────┘
                        │
                        │ clean/internal messages
                        ↓
                Xyzxyz Trading System
```

The gateway is essentially the **translator + receiver + protector** between the outside exchange and Xyzxyz's internal systems.

---

# 2. What comes into the Market Data Gateway?

Primarily **market data**.

For example:

### Prices

```text
Toyota
Bid: 2999
Ask: 3000
```

### Trades

```text
Toyota
100 shares traded @ 3000
```

### Order-book updates

```text
BUY
2999 → 500 shares
2998 → 300 shares

SELL
3000 → 200 shares
3001 → 400 shares
```

### Other exchange information

Depending on the exchange:

- trading status
- instrument information
- auction information
- market statistics
- reference data
- trading halts
- sequence numbers
- timestamps

---

# 3. What does it actually do?

At high level:

```text
Exchange
   │
   │ 1. Receive
   ↓
Market Data Gateway
   │
   │ 2. Decode
   ↓
   │
   │ 3. Validate
   ↓
   │
   │ 4. Detect missing data
   ↓
   │
   │ 5. Convert to internal format
   ↓
   │
   │ 6. Distribute
   ↓
Trading Systems
```

These six words are worth remembering:

> **Receive → Decode → Validate → Recover → Normalize → Distribute**

---

# 4. RECEIVE

The gateway listens to the exchange's market-data connection.

Conceptually:

```text
Exchange
   │
   │ network packets
   ↓
┌──────────────────┐
│ Market Data GW   │
│                  │
│ NIC / Network    │
└──────────────────┘
```

Depending on the exchange, this could involve:

- UDP
- UDP multicast
- TCP
- exchange-specific transport
- dedicated network connectivity

For high-volume market data, **UDP multicast is very common**, but don't memorize "market data = UDP" as an absolute rule.

---

# 5. DECODE

The exchange sends a protocol-specific message.

Imagine the raw message conceptually contains:

```text
Message:
-------------------
Message Type = Trade
Symbol       = Toyota
Price        = 3000
Quantity     = 100
Sequence     = 123456
Timestamp    = ...
-------------------
```

The gateway needs to understand that protocol.

So:

```text
RAW BYTES
   ↓
Exchange protocol parser
   ↓
Internal message
```

For example, internally Xyzxyz might represent it as something like:

```cpp
struct Trade
{
    Symbol symbol;
    Price price;
    Quantity quantity;
    uint64_t sequence;
    Timestamp timestamp;
};
```

The exact implementation is exchange-specific.

---

# 6. VALIDATE

Now the gateway shouldn't blindly trust everything it receives.

It can check things such as:

```text
Is message valid?
Is sequence number correct?
Is message type known?
Is price/quantity valid?
Is the session healthy?
```

For example:

```text
Received:

1001
1002
1003
1005
```

The gateway immediately notices:

```text
1004 is missing!
```

That's a **market-data gap**.

---

# 7. RECOVER

This is one of the most important gateway responsibilities.

If:

```text
1001
1002
1003
1005
```

arrives, the gateway knows that `1004` is missing.

Depending on the exchange's protocol, it may:

```text
             Gateway
                │
                │ "I missed sequence 1004"
                ↓
        Recovery/Replay Server
                │
                ↓
             Message 1004
```

Or the system may switch/recover from another feed.

So the gateway helps ensure:

> **The internal trading system doesn't unknowingly operate on incomplete market data.**

---

# 8. NORMALIZE

This is a very useful concept.

Suppose Xyzxyz connects to:

```text
Tokyo Stock Exchange
NASDAQ
NYSE
Other venues
```

Each exchange can have a different protocol.

You don't want the rest of your trading system to understand every exchange's protocol.

Without a gateway abstraction:

```text
Trading System
   ├── TSE protocol knowledge
   ├── NASDAQ protocol knowledge
   ├── NYSE protocol knowledge
   └── Other protocol knowledge
```

That's messy.

Instead:

```text
TSE ───────→ TSE Gateway ──────┐
                               │
NASDAQ ─────→ NASDAQ Gateway ──┼──→ Common Internal Market Data
                               │
NYSE ───────→ NYSE Gateway ────┘
```

Now the trading system can deal with something conceptually common:

```cpp
MarketUpdate
{
    symbol;
    bid;
    ask;
    quantity;
    timestamp;
};
```

The gateway handles the exchange-specific ugliness.

---

# 9. DISTRIBUTE

After processing the data, the gateway needs to give it to other Xyzxyz components.

For example:

```text
                 Market Data Gateway
                         │
              ┌──────────┼──────────┐
              ↓          ↓          ↓
         Strategy A  Strategy B  Risk System
```

Or:

```text
Market Data Gateway
        │
        ↓
 Market Data Bus
        │
   ┌────┼─────┐
   ↓    ↓     ↓
 Algo  Risk  Order System
```

The exact internal architecture can vary considerably.

---

# 10. So what is the gateway NOT doing?

This is important.

The Market Data Gateway generally isn't the place where the trading strategy decides:

> "Toyota looks cheap. BUY!"

Instead:

```text
Exchange
   ↓
Market Data Gateway
   ↓
Trading System
   ↓
Strategy
   ↓
"BUY!"
```

The gateway's job is primarily:

> **Get accurate exchange data into the internal system quickly and safely.**

---

# 11. What about the Order Gateway?

Don't confuse the two.

### Market Data Gateway

```text
EXCHANGE
    │
    │ prices / trades / book
    ↓
XYZXYZ
```

### Order Gateway

```text
XYZXYZ
    │
    │ BUY / SELL
    ↓
EXCHANGE
```

So:

```text
                  EXCHANGE
                     │
          ┌──────────┴──────────┐
          │                     │
          │ Market Data         │ Orders
          ↓                     ↑
   Market Data GW          Order Gateway
          │                     ↑
          ↓                     │
       Trading System ──────────┘
```

**Market Data Gateway = mostly inbound**

**Order Gateway = mostly outbound**

There will also be responses in both directions, of course.

---

# 12. Why might there be multiple Market Data Gateways?

Suppose one gateway dies:

```text
Exchange
   │
   ├────────→ Gateway A ❌
   │
   └────────→ Gateway B
```

You don't want your entire trading system to suddenly become blind.

So you can have redundancy.

Another reason is **capacity**:

```text
Exchange
   │
   ├──→ Gateway A
   ├──→ Gateway B
   └──→ Gateway C
```

Different gateways could handle different:

- exchanges
- instruments
- feeds
- sessions
- market-data channels

The exact architecture depends on the exchange and firm's design.

---

# 13. Primary + backup feed

There's another important concept.

The exchange might provide multiple market-data feeds.

For example:

```text
                    EXCHANGE
                    /       \
             Primary Feed   Backup Feed
                  │             │
                  ↓             ↓
             Gateway A       Gateway B
                  │             │
                  └─────┬───────┘
                        ↓
                  Trading System
```

If the primary feed has a problem, the system can use the backup.

This is **high availability**, rather than simply "load balancing."

---

# 14. Where does performance come in?

This is where your **C++ role** becomes relevant.

Imagine the exchange sends:

```text
1 million
5 million
10 million
100 million
```

updates during busy periods.

The gateway has to process them extremely quickly.

You don't want:

```text
packet
 ↓
malloc
 ↓
copy
 ↓
mutex
 ↓
another copy
 ↓
database
 ↓
strategy
```

on every message.

Instead, low-latency designs may care about:

```text
NIC
 ↓
Receive
 ↓
Parse
 ↓
Minimal copying
 ↓
Preallocated memory
 ↓
Efficient queue
 ↓
Trading system
```

And then C++ topics become relevant:

- cache locality
- memory allocation
- lock contention
- atomics
- lock-free structures where justified
- thread affinity
- batching
- NUMA
- false sharing
- zero/minimal-copy techniques

**But we don't need to dive into those yet.**

---

# 15. The complete high-level picture

Keep this picture in your head:

```text
                         STOCK EXCHANGE
                              │
                              │
                   Market Data Feed
                    (raw messages)
                              │
                              ↓
                 ┌──────────────────────┐
                 │  MARKET DATA GATEWAY │
                 │                      │
                 │  Receive             │
                 │     ↓                │
                 │  Decode              │
                 │     ↓                │
                 │  Validate            │
                 │     ↓                │
                 │  Gap Detection       │
                 │     ↓                │
                 │  Recovery            │
                 │     ↓                │
                 │  Normalize           │
                 │     ↓                │
                 │  Distribute          │
                 └──────────┬───────────┘
                            │
                            ↓
                  XYZXYZ TRADING SYSTEM
                            │
              ┌─────────────┼─────────────┐
              ↓             ↓             ↓
          Order Book      Strategy       Risk
                            │
                            ↓
                       BUY / SELL
                            │
                            ↓
                     ORDER GATEWAY
                            │
                            ↓
                         EXCHANGE
```

### If the interviewer asks:

**"What is the purpose of a market-data gateway?"**

A strong simple answer is:

> **"The market-data gateway is the boundary between the exchange's market-data feed and our internal trading system. It receives the exchange's protocol messages, decodes and validates them, detects sequence gaps and performs recovery when required, converts them into an internal representation, and distributes the data to downstream trading components. Since market data is latency-sensitive and high-volume, the gateway also needs to be designed for high throughput, low latency and minimal copying."**

That answer gives you **business understanding + networking + reliability + C++ performance awareness** without going too deep.

The next layer I would learn is **exactly what happens inside the gateway when one UDP multicast packet arrives** — NIC → kernel → socket → buffer → C++ thread → parser → sequence check → internal queue. That's where your C++/multithreading interview knowledge connects directly to this architecture.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #13 | lines 3251-3751 -->
## USER #13

Okay, so this is my version where the market data gateway lies. So market data gateway is basically stands in between the exchange and our local trading system. So market data is like always huge. So what market data gateway do is basically receive the data from the exchange and first decode it or deserialize it I can say and then validates it. Validation is also an important step. After that it basically check if there is some missing bits, maybe the sequence number or something. Then it will try to recover it or maybe pass it to other server to ask the exchange to resend it to the gateway or something. And then basically after the recovery step, it will basically translate the data into our internal trading data. C++ kind of structure or something so that our internal trading system can understand it properly instead of the raw by transmitted by. So the raw protocol is transmitted by the exchange system. And finally the market data is like too much and volume is very high in little latency is very sensitive. So we need to design something which is high for foot, low latency. And we can achieve that by minimum cost. So we need to do that by minimum cost. So we need to use proper multi-creding and pinning the cores to handle the things separately, less context switching, cache warming, better usage of physical RAM, load of flow and all such stuff. Pre-roading with the memory. So this is what my industry is. So this is my understanding. And it is only one way and mostly using UDP multicast because the volume is very high. And loss of data here can still be justified by some way. Though we don't allow, we prefer not lose the data. But still if something was due to it, we can recover it. So we don't want to recover it. And we always don't want to use the data because it's time taking as well. It works with acknowledgement and release and retransfer things. So we don't want to use it. It's time taking as well. It's time taking as well. It works with acknowledgement and release and retransfer things.

## ASSISTANT

Yes — **your understanding is fundamentally correct**. 👍 You have the right architecture and the right reasons. I would only correct a few statements so you don't get caught by the interviewer on terminology.

Let's go through your explanation piece by piece.

---

## 1. Your main statement is correct

You said:

> Market Data Gateway stands between the exchange and our local trading system.

**Exactly.**

```text
Exchange
   │
   │ Market Data
   ▼
Market Data Gateway
   │
   │ Internal Market Data
   ▼
Xyzxyz Trading System
```

The gateway is essentially the **boundary/adapter between the external exchange protocol and Xyzxyz's internal trading infrastructure**.

---

## 2. Receive → Decode → Validate

You said:

> Receive the data → decode/deserialize → validate.

Correct.

I would use **"parse/decode"** rather than "deserialize" in an interview.

Why?

The exchange is generally sending a **binary wire protocol**, not necessarily serializing a C++ object using something like:

```cpp
serialize(MyCppObject)
```

So say:

> "We receive the raw network messages and parse/decode the exchange-specific protocol."

For example:

```text
Raw bytes
   ↓
Exchange protocol parser
   ↓
Message
{
    symbol
    price
    quantity
    sequence
    timestamp
}
```

---

## 3. Sequence-number checking — absolutely correct

You mentioned missing bits / sequence numbers.

This is **very important**.

Suppose the exchange sends:

```text
1001
1002
1003
1004
1005
```

but we receive:

```text
1001
1002
1003
1005
```

The gateway says:

```text
Expected = 1004
Received = 1005

       GAP!
```

Now it needs to recover the missing information.

---

## 4. Your recovery explanation needs one small correction

You said:

> It may pass it to another server to ask the exchange to resend it.

Yes, **conceptually correct**, but don't say this is always exactly how it works.

Different exchange protocols provide different recovery mechanisms.

You could have:

```text
              Exchange
             /        \
        Live Feed    Recovery Feed
           │             │
           ↓             ↓
       Gateway A      Recovery
                        Server
```

Or the gateway could request missing messages from a replay/recovery service.

Or it might use another redundant feed.

So in an interview:

> "If a sequence gap is detected, the gateway uses the exchange's recovery mechanism, such as a replay/recovery service or redundant feed, to obtain the missing messages."

That's safer.

---

# 5. Then normalize to internal representation

You explained this very well.

The exchange might have:

```text
Exchange protocol A
```

while our internal system wants:

```cpp
struct MarketUpdate
{
    Symbol symbol;
    Price price;
    Quantity quantity;
    uint64_t sequence;
};
```

So:

```text
Exchange-specific format
          ↓
    Market Data GW
          ↓
Internal representation
          ↓
Xyzxyz Trading System
```

This is one of the major reasons the gateway exists.

The rest of the trading system doesn't need to know:

> "How exactly does TSE encode this particular message?"

The gateway handles that.

---

# 6. Your performance reasoning is also correct

You said:

> Market data is huge, volume is very high and latency-sensitive.

**Exactly.**

And this leads directly to C++ engineering decisions.

For example:

```text
Millions of messages
        ↓
     Gateway
        ↓
   parse quickly
        ↓
 minimal copying
        ↓
 efficient queue
        ↓
 Trading System
```

You mentioned:

- multithreading
- CPU/core pinning
- less context switching
- cache
- physical RAM
- pre-allocation

All of these are relevant.

But I'd phrase them more precisely.

### Instead of:

> "minimum cost"

Say:

> **"minimal overhead and minimal latency."**

### Instead of:

> "pre-loading memory"

Say:

> **"pre-allocating memory to avoid allocations on the hot path."**

### Instead of:

> "better usage of physical RAM"

I'd say:

> **"good cache locality and NUMA awareness."**

Those sound much stronger in a C++ interview.

---

# 7. One important thing: don't automatically say "multithreading"

This is subtle.

You said:

> We need proper multithreading and pinning the cores.

That's reasonable, but don't imply:

> "More threads = faster."

In low-latency systems, **too many threads can actually make things worse**.

For example:

```text
Thread A
   ↓
Thread B
   ↓
Thread C
   ↓
Thread D
```

could introduce:

- context switching
- synchronization
- cache misses
- queue overhead
- contention

Sometimes a very efficient design is:

```text
Core 1
  ↓
Network receive + parsing

Core 2
  ↓
Processing

Core 3
  ↓
Strategy
```

with carefully designed communication between them.

And sometimes even fewer threads are preferable.

So say:

> "We would carefully choose the threading model based on workload, and use CPU affinity where it improves determinism and reduces scheduling overhead."

That's a better senior-level answer.

---

# 8. Your UDP explanation is mostly right

You said:

> Market data is mostly using UDP multicast because volume is very high.

Yes, **UDP multicast is commonly used for high-volume market-data distribution**.

The important reason isn't simply:

> "UDP is faster."

It's more:

```text
High-volume market data
        +
Many receivers
        +
Don't want TCP connection state/retransmission
        ↓
UDP multicast can be very efficient
```

For example:

```text
                   Exchange
                      │
                UDP multicast
                      │
          ┌───────────┼───────────┐
          ↓           ↓           ↓
       Xyzxyz A    Xyzxyz B    Xyzxyz C
```

The exchange doesn't need to establish a separate stream for every consumer in the same way as unicast.

---

# 9. But be careful with this sentence

You said:

> Loss of data can still be justified.

I would **NOT** say that in your Xyzxyz interview.

It can sound like:

> "We don't care if market data is lost."

That's not what we mean.

Instead say:

> **"UDP does not guarantee delivery, so the application must detect and recover missing data."**

That's much better.

The philosophy is:

```text
UDP
 ↓
Possible packet loss
 ↓
Sequence number detects gap
 ↓
Recovery
 ↓
Consistent market state
```

We **don't accept incorrect/incomplete market state as normal**.

---

# 10. And your TCP explanation needs a small refinement

You said:

> We don't want TCP because it works with acknowledgement and retransmission and is time-consuming.

The basic idea is right, but don't make it sound like:

> **TCP = slow**

That's too simplistic.

TCP is actually highly optimized and can be extremely fast.

The better explanation is:

> "For very high-volume market-data distribution, UDP multicast is often preferred because we don't need TCP's connection-oriented reliability and retransmission semantics on the primary feed. TCP retransmission can also introduce head-of-line blocking, where a later message cannot be delivered to the application until an earlier missing segment is recovered."

That **head-of-line blocking** point is particularly good for an interview.

---

# 11. Your complete answer — interview version

If the Xyzxyz interviewer asks:

> **"What does a market-data gateway do?"**

I would want you to answer approximately this:

> "The market-data gateway sits between the exchange and our internal trading system. It receives the exchange's market-data feed, typically as an exchange-specific network protocol. It parses and decodes the raw messages, validates them, and uses sequence numbers to detect any gaps or missing messages. If a gap is detected, it uses the exchange's recovery mechanism, such as a replay service or redundant feed, to recover the missing data.
>
> After that, the gateway converts the exchange-specific messages into our internal market-data representation and distributes them to downstream trading components.
>
> Since market data is typically high-volume and latency-sensitive, the gateway needs to be designed for high throughput and low latency. On the C++ side, we would pay attention to memory allocation on the hot path, unnecessary copies, cache locality, CPU affinity, NUMA, synchronization and the threading model.
>
> UDP multicast is commonly used for high-volume market-data feeds because it provides efficient distribution without TCP's retransmission and ordering semantics. However, since UDP doesn't guarantee delivery, sequence numbers and application-level recovery are important."

**That is a very good senior C++ answer.**

---

## One correction I'd especially remember

Your mental model should be:

```text
             EXCHANGE
                 │
                 │ UDP multicast
                 │
                 ▼
       ┌───────────────────┐
       │ Market Data       │
       │ Gateway           │
       │                   │
       │ Receive           │
       │ ↓                 │
       │ Decode            │
       │ ↓                 │
       │ Validate          │
       │ ↓                 │
       │ Sequence Check    │
       │ ↓                 │
       │ Recovery if gap   │
       │ ↓                 │
       │ Normalize         │
       │ ↓                 │
       │ Distribute        │
       └─────────┬─────────┘
                 │
                 ▼
        XYZXYZ TRADING SYSTEM
```

And **one more important thing**:

The market-data path is *logically* mostly:

```text
Exchange → Xyzxyz
```

but recovery can require communication back toward the exchange/recovery service:

```text
Exchange ───────→ Live Feed ───────→ Gateway
                                      │
                                      │ GAP!
                                      ↓
Gateway ───────→ Recovery Request ─→ Exchange
                                      │
Gateway ←─────── Missing Data ───────┘
```

So don't say **"market data gateway is strictly one-way."**

Say **"the primary market-data feed is inbound, while recovery/control traffic can be bidirectional."**

Your understanding is now at a good level. The **next thing I'd drill into is the actual journey of one UDP packet**: `Exchange → NIC → kernel → socket → C++ receive buffer → parser → sequence check → internal queue`. That's where the interviewer can start testing your C++ and Linux knowledge.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #14 | lines 3752-4507 -->
## USER #14

Before moving to the order gateway, let's discuss load balancing and things and what different approach will come into the chat and elaborate our answer. What load of software may be now? So is there
  only one gateway, multi data gateway server or like the multiple servers working together with the load balancing and like how? How different combinations can be used to get paid and what's the
  benefit. You can show the later table format as well across them. And also an example of how generally exchange protocol message looks like and how it decodes and how it's finally transmitted in the
  gateway server.

## ASSISTANT

Yes. Now we're at the **interesting architecture level**. And for a Xyzxyz interview, I would think about load balancing as **several different designs**, not simply "put a load balancer in front of 3 servers."

One important Japan-specific point first: JPX itself documents multicast market-data connectivity such as ITCH for J-GATE, and JPX's connectivity ecosystem supports high-performance market-data setups. So the UDP/multicast discussion is very relevant to a Japan trading interview. citeturn0search0turn0search1

---

# 1. First: Does there have to be only one Market Data Gateway?

**No.**

You can have:

### Design A — One gateway

```text
                    Exchange
                       │
                  Market Data
                       │
                       ▼
                ┌────────────┐
                │ Gateway 1  │
                └─────┬──────┘
                      │
                      ▼
                Trading System
```

Very simple.

### Why would you do this?

- Simple
- Cheap
- Easy to operate
- Low latency
- Fewer moving parts

### Problem?

Gateway dies:

```text
Gateway 1 ❌
     ↓
No market data
```

That's a huge problem for a trading system.

So production systems generally need redundancy.

---

# 2. Design B — Primary + Backup

This is probably the **first architecture you should understand well**.

```text
                         Exchange
                        /        \
                       /          \
                Feed A              Feed B
                  │                   │
                  ▼                   ▼
             Gateway A           Gateway B
              PRIMARY             BACKUP
                  │                   │
                  └────────┬──────────┘
                           ▼
                     Trading System
```

Normally:

```text
Gateway A → ACTIVE
Gateway B → STANDBY
```

If A fails:

```text
Gateway A ❌

Gateway B
   ↓
becomes active
```

### Benefit

**High availability.**

### Important:

This isn't really **load balancing**.

It's **failover / redundancy**.

That's an important distinction for your interview.

---

# 3. Design C — Active/Active gateways

Now both gateways are running.

```text
                         Exchange
                            │
                  Market Data Feed
                            │
                 ┌──────────┴──────────┐
                 ↓                     ↓
             Gateway A             Gateway B
               ACTIVE                ACTIVE
                 │                     │
                 └──────────┬──────────┘
                            ↓
                     Trading System
```

But now we have an important question:

> **Why do I need two gateways processing the same data?**

There are a few possibilities.

### Redundant processing

Both receive the same feed:

```text
Gateway A → process
Gateway B → process
```

You might use one as the preferred output and keep the other synchronized/ready.

This gives excellent fault tolerance but **duplicates work**.

---

# 4. Design D — Active/Active with partitioning

This is more like actual **load distribution**.

Suppose we have:

```text
100,000 instruments
```

We could partition them.

```text
Exchange
   │
   ├───────────────┐
   │               │
   ▼               ▼
Gateway A       Gateway B
   │               │
Symbols          Symbols
A-M              N-Z
   │               │
   └───────┬───────┘
           ▼
      Trading System
```

Now:

```text
Gateway A → symbols A-M
Gateway B → symbols N-Z
```

### Benefit

You distribute CPU/network/parser workload.

### Problem

Now you have to handle:

- partitioning
- rebalancing
- failover
- state ownership
- subscriptions
- recovery

It becomes more complicated.

---

# 5. Design E — Multiple gateways by exchange

This is actually a very natural architecture.

Suppose Xyzxyz connects to:

```text
TSE
NASDAQ
NYSE
CME
etc.
```

Instead of one giant gateway understanding everything:

```text
TSE
 │
 ▼
TSE Gateway ────────┐
                    │
NASDAQ              │
 │                  │
 ▼                  ├──→ Internal Market Data
NASDAQ Gateway ─────┤
                    │
NYSE                │
 │                  │
 ▼                  │
NYSE Gateway ───────┘
```

Each gateway knows the specific exchange protocol.

This is a very clean separation.

---

# 6. Design F — Multiple gateways for multiple feeds

This is another important one.

An exchange might provide:

```text
Primary Feed
Secondary Feed
Recovery Feed
```

You could have:

```text
                    Exchange
                   /    |     \
                  /     |      \
             Primary  Secondary Recovery
                │        │         │
                ▼        ▼         ▼
              GW-A      GW-B     Recovery
                │        │         │
                └────┬───┘         │
                     │             │
                     └──────┬──────┘
                            ▼
                     Trading System
```

This is particularly useful for **resilience and recovery**.

---

# 7. So where does a traditional Load Balancer fit?

Here's the important thing:

For a normal web application, we might do:

```text
                   Clients
                      │
                      ▼
               Load Balancer
                /    |    \
               ↓     ↓     ↓
             Web1  Web2  Web3
```

Easy.

But for **low-latency market data**, we don't automatically do:

```text
Exchange
   ↓
Load Balancer
   ↓
GW1 / GW2 / GW3
```

Why?

Because now we've introduced another network component:

```text
Exchange
   ↓
Load Balancer
   ↓
Gateway
```

That can add:

- latency
- jitter
- another failure point
- packet processing
- complexity

And multicast doesn't naturally behave like ordinary HTTP traffic that you simply distribute through a traditional L4/L7 load balancer.

So **don't say "we put a load balancer in front of market-data gateways" as your default answer.**

---

# 8. Then how do we "load balance"?

There are several ways.

### Approach 1 — Network-level multicast

The exchange sends:

```text
            Multicast
               │
        ┌──────┴──────┐
        ▼             ▼
      GW-A           GW-B
```

The network delivers the multicast packets to subscribed receivers.

No traditional application load balancer is necessarily involved.

---

### Approach 2 — Partition the feed

```text
Exchange
   │
   ├── Channel 1 ──→ GW-A
   ├── Channel 2 ──→ GW-B
   ├── Channel 3 ──→ GW-C
   └── Channel 4 ──→ GW-D
```

Now each gateway processes a subset of the data.

This can be much more appropriate for high-throughput systems.

---

### Approach 3 — Partition by instrument

```text
GW-A → TSE symbols 1-10000
GW-B → TSE symbols 10001-20000
GW-C → TSE symbols 20001-30000
```

Again, the application itself understands ownership.

---

### Approach 4 — Active/standby

Not really load balancing:

```text
GW-A → ACTIVE
GW-B → STANDBY
```

The objective is **availability**, not throughput.

---

# 9. Here's the comparison you asked for

| Architecture | Main purpose | Performance | Availability | Complexity |
|---|---|---:|---:|---:|
| Single Gateway | Simplicity | ⭐⭐⭐⭐⭐ | ⭐ | ⭐ |
| Primary + Backup | Failover | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| Active + Active duplicate | Redundancy | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| Active + Active partitioned | Scale | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| Gateway per exchange | Isolation | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| Feed/channel partitioning | Throughput | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| Traditional LB → gateways | Generic distribution | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| Multicast + multiple receivers | Market-data distribution | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |

**The key interview insight:**

> In low-latency market-data systems, we often don't solve scalability with a conventional load balancer. We can use multiple feeds, multicast, channel partitioning, instrument partitioning, and active/standby or active/active gateway architectures depending on the requirement.

---

# 10. Now let's look at an actual message

This is where your question gets interesting.

Let's use a **simplified ITCH-like binary market-data message**. This is illustrative—not the exact JPX wire format.

Suppose the exchange wants to tell us:

> Toyota — new sell order — 200 shares at ¥3,001.

It might conceptually send bytes like:

```text
01 00 00 00 00 12 34 56
41 42 43 44 00 00 00 07
00 00 0B B9
00 00 00 C8
```

Don't worry about the actual values yet.

Imagine the protocol specification says:

```text
Offset   Size    Field
--------------------------------
0        1       Message Type
1        8       Sequence Number
9        4       Symbol
13       4       Price
17       4       Quantity
```

So the gateway knows:

```text
Raw bytes
   │
   ▼
┌─────────────────────────────────────┐
│ 01 | 00 00 00 00 12 34 56 | ...   │
└─────────────────────────────────────┘
   │
   │ protocol specification
   ▼
Message Type = Add Order
Sequence     = 1193046
Symbol       = Toyota
Price        = 3001
Quantity     = 200
```

---

# 11. What does the C++ gateway actually do?

It might conceptually have something like:

```cpp
struct MarketUpdate
{
    uint64_t sequence;
    Symbol symbol;
    Price price;
    uint32_t quantity;
};
```

The receive thread gets bytes:

```text
NIC
 ↓
Socket
 ↓
receive buffer
 ↓
Parser
```

Then:

```cpp
MarketUpdate update;

update.sequence = parse_sequence(buffer);
update.symbol   = parse_symbol(buffer);
update.price    = parse_price(buffer);
update.quantity = parse_quantity(buffer);
```

And then:

```text
Exchange bytes
      ↓
   Parser
      ↓
MarketUpdate
      ↓
Internal queue / bus
      ↓
Trading system
```

---

# 12. But in a low-latency system, be careful with this

I **wouldn't necessarily create a brand-new heap object for every packet**:

```cpp
auto update = new MarketUpdate;  // ❌ potentially expensive hot path
```

and then:

```text
malloc
copy
queue
free
```

millions of times.

Instead, you might use:

- preallocated buffers
- object pools
- ring buffers
- fixed-size structures
- zero/minimal-copy techniques
- careful ownership

For example:

```text
┌─────────────────────────────────────┐
│ Preallocated Ring Buffer            │
│                                     │
│ [Update][Update][Update][Update]    │
│    ↑                                │
│ producer                            │
│                                     │
│              ↑                      │
│           consumer                  │
└─────────────────────────────────────┘
```

This is where your C++ knowledge becomes very relevant.

---

# 13. And how does it finally reach the trading system?

Something like:

```text
               EXCHANGE
                   │
                   │ UDP multicast
                   ▼
             ┌───────────┐
             │ NIC       │
             └─────┬─────┘
                   │
                   ▼
             Receive Thread
                   │
                   ▼
              Raw Buffer
                   │
                   ▼
                Parser
                   │
                   ▼
             Sequence Check
                   │
          ┌────────┴────────┐
          │                 │
        GAP               OK
          │                 │
          ▼                 ▼
      Recovery         Normalize
                            │
                            ▼
                       Ring Buffer
                            │
                            ▼
                    Trading System
                            │
                            ▼
                       Strategy
```

That is a **very good mental model for the entire market-data side**.

---

# 14. One subtle thing: "load balancing" vs "redundancy"

I really want you to remember this distinction for your interview.

### Load balancing

Goal:

> **Spread work.**

```text
             Feed
              │
       ┌──────┼──────┐
       ↓      ↓      ↓
      GW1    GW2    GW3
```

### Redundancy

Goal:

> **Survive failure.**

```text
             Feed
             /   \
            ↓     ↓
          GW1    GW2
         ACTIVE  BACKUP
```

### Scaling

Goal:

> **Handle more data.**

```text
             Huge Feed
                 │
       ┌─────────┼─────────┐
       ↓         ↓         ↓
     Channel1  Channel2  Channel3
       ↓         ↓         ↓
      GW1       GW2       GW3
```

These three words are often mixed together, but they're different design goals.

---

# 15. And for JPX specifically

This is actually useful for your Japan interview.

JPX documents that for **J-GATE**, trading connectivity can use APIs or OUCH, while market-data connectivity can use APIs or **ITCH**, which JPX describes as a multicast market-data receiver protocol. citeturn0search0

JPX also publishes multicast bandwidth requirements—for example, its current FAQ lists **J-GATE ITCH at an expected 69.3 Mbps**, while some FLEX market-data services require substantially more bandwidth. citeturn0search4

So your conceptual architecture:

```text
JPX
 │
 │ ITCH / multicast market data
 ▼
Xyzxyz Market Data Gateway
 │
 ├── parse
 ├── sequence check
 ├── recovery
 ├── normalize
 └── distribute
 │
 ▼
Xyzxyz Trading System
```

isn't just theoretical—it maps well to the kind of connectivity terminology used by Japanese exchanges. Just don't claim that **every TSE/JPX feed uses exactly the same protocol**; different JPX services have different interfaces. citeturn0search0turn0search3

---

## The architecture I would keep in your head for the interview

```text
                       EXCHANGE
                          │
                 Market Data Feed
                          │
              ┌───────────┴───────────┐
              │                       │
          Feed A                   Feed B
              │                       │
              ▼                       ▼
         Gateway A               Gateway B
         ACTIVE                  BACKUP
              │                       │
              └──────────┬────────────┘
                         │
                  Internal Market Data
                         │
                         ▼
                  Trading System
                         │
                         ▼
                      Strategy
```

And if **scale** becomes the requirement:

```text
                       EXCHANGE
                          │
                 Multiple Channels
                  /       |       \
                 ↓        ↓        ↓
               GW-A     GW-B     GW-C
                 \        |        /
                  \       |       /
                   Trading System
```

And if **failure** is the requirement:

```text
                    EXCHANGE
                   /        \
                  ↓          ↓
                GW-A       GW-B
               ACTIVE      STANDBY
                  │          │
                  └────┬─────┘
                       ↓
                 Trading System
```

This is the point where I'd next go one level deeper into **"Okay, I have Gateway A and Gateway B receiving the same multicast feed — how do I prevent duplicate market data, how do I choose the active one, and what happens when A dies?"** That's where **sequence numbers, leader/active selection, failover, duplicate suppression, and load balancing** all connect together.

<!-- source: raw/2026-09-09_string_view_modification.md | USER #15 | lines 4508-5258 -->
## USER #15

Okay, so only one server, one gateway is bad of course. It can help in so many things like latency will be low and simplicity. But if it dies, then the whole system will be bad. When it comes to the second part, what you say, there is two gateway, one is active to the standby. So I believe we are basically feeding the same thing in both the gateway because it's a backup thing. And we have to activate it when the gateway A really failed or like goes down. So B should be immediately up and it should work on the same thing where gateway A will be for a round which you call like failover or latency. Design C is the same thing as design B. Gateway A and Gateway B is actively receiving all the field data and working similarly and give the best out of them. Both are processing duplicate work. And this is like go for fault conference. Then use the active activity. Received from A to M symbols here, N to Z symbols here. But of course, because these are the two gateways, these are basically handling hitting-titting characters of symbols. So if any one of them falls back, then the lower will go to the other gateway. So we need a complete duplicate system for this, right? In design B. In design E, you said again, we have DSE gateway, NASDAQ gateway, and DSEA with Z gateway, yeah. But again, there are only single gateways, so we need multiple gateways for each. In design F, primary feed, secondary feed, recovery feed, I don't understand what they are primary, secondary, recovery, are they are different and not like the same market data. Load balancer, as we suggested, load balancer is basically adding one more component in between which will bad for low-ltsa things. So, they generally avoid it, but can be used. Then we will be further, later we will check for how load of the elements are here. This is my understanding, but I have a lot of questions. Okay.

## ASSISTANT

Yes — **your understanding is mostly correct**. The main thing I would fix is the distinction between **redundancy** and **load balancing**.

Let me clean up each design because this is exactly the kind of distinction that can come up in a Xyzxyz interview.

---

## 1. Design A — Single Gateway

```text
Exchange
   │
   ▼
Gateway A
   │
   ▼
Trading System
```

You understood this correctly.

### Advantages
- Very simple
- Very low latency
- Easy to operate
- No coordination between gateways

### Problem

If Gateway A crashes:

```text
Exchange
   X
Gateway A  ← DEAD
   X
Trading System
```

Market data stops.

So **Gateway A is a single point of failure (SPOF).**

---

# 2. Design B — Active / Standby

This is where your understanding is correct, but there is an important detail.

```text
                  ┌── Gateway A ──┐
Exchange ────────┤                ├── Trading System
                  └── Gateway B ──┘
                     STANDBY
```

Typically, **both A and B can receive the market-data feed**, so B is already connected and ready.

But:

> **Only A is allowed to produce the authoritative output to the trading system.**

B is basically saying:

> "I'm receiving and processing the feed too, and I'm ready to take over if A dies."

### Example

```text
Exchange
   │
   ├──────────────► Gateway A
   │                  ACTIVE
   │                    │
   │                    ▼
   │              Trading System
   │
   └──────────────► Gateway B
                      STANDBY
```

Now A crashes:

```text
Exchange
   │
   ├──► Gateway A  ❌ DEAD
   │
   └──► Gateway B  ✅ ACTIVE
                       │
                       ▼
                 Trading System
```

This is **failover**.

### Why have B processing the same data?

Because if B were completely stopped, then when A dies you'd have to:

1. Start B
2. Connect B
3. Synchronize B
4. Catch up on market data
5. Become active

That could take too long.

Instead B is already "warm."

---

# 3. One very important correction

You said:

> "B should immediately be up and it should work on the same thing where A was."

**Yes. Exactly.**

But how does B know where A was?

This is where **sequence numbers** become extremely important.

Suppose the exchange sends:

```text
1001
1002
1003
1004
1005
1006
...
```

Both gateways receive:

```text
Gateway A: 1001 1002 1003 1004 1005 1006
Gateway B: 1001 1002 1003 1004 1005 1006
```

A dies after processing:

```text
1001 ... 1005
```

B has already processed:

```text
1001 ... 1006
```

So B can take over from the correct sequence position.

There are additional details around **which output is authoritative, synchronization, duplicate suppression and recovery**, but your basic mental model is right.

---

# 4. Design C — Active / Active duplicate

You also understood this correctly.

```text
                 ┌── Gateway A ──┐
                 │    ACTIVE     │
Exchange ────────┤               ├── Trading System
                 │               │
                 └── Gateway B ──┘
                      ACTIVE
```

Both gateways are doing the work.

For example:

```text
Exchange
   │
   ├──── multicast ───► A
   │                     │
   │                     └── processes data
   │
   └──── multicast ───► B
                         │
                         └── processes data
```

So yes:

> **They are processing duplicate work.**

Why would we intentionally do that?

### Reliability.

If A suddenly dies:

```text
A ❌
B ✅
```

B is already processing the feed.

You don't need to wait for B to initialize.

---

## But there is a problem

If both A and B send the same update downstream:

```text
A ──► Update 1001 ──┐
                    ├──► Trading System
B ──► Update 1001 ──┘
```

The trading system could receive:

```text
1001
1001   ← duplicate
1002
1002   ← duplicate
1003
1003   ← duplicate
```

So we need some mechanism to make sure the downstream system has **one authoritative stream**.

That's why active/active is more complicated.

---

# 5. Design D — Active / Active partitioned

This one is **different**.

You correctly understood the idea:

```text
                 ┌── Gateway A ──► A-M symbols
Exchange ────────┤
                 └── Gateway B ──► N-Z symbols
```

Now A and B are **not doing duplicate work**.

For example:

```text
Gateway A:
AAPL
AMZN
AMD
...
M
```

Gateway B:

```text
NVIDIA
NFLX
...
Z
```

So:

```text
               Exchange
                  │
          ┌───────┴───────┐
          ▼               ▼
     Gateway A       Gateway B
      A-M symbols     N-Z symbols
          │               │
          └───────┬───────┘
                  ▼
            Trading System
```

### Main purpose

**Scale / distribute workload.**

Imagine:

```text
Market data = 2 million messages/sec
```

One gateway might struggle.

So:

```text
Gateway A → 1 million msg/sec
Gateway B → 1 million msg/sec
```

This is **load distribution**.

---

## But now we have a different failure problem

Suppose:

```text
Gateway A → A-M
Gateway B → N-Z
```

A dies.

Now:

```text
A-M → NOTHING
```

So we need redundancy.

A more realistic architecture could therefore be:

```text
                 Exchange
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
       Gateway A            Gateway B
       A-M ACTIVE           N-Z ACTIVE
          │                   │
          │                   │
       Gateway C            Gateway D
       A-M BACKUP           N-Z BACKUP
```

Now we have **both scaling AND redundancy**.

That's a key point:

> A production system can combine multiple designs.

---

# 6. Design E — Gateway per exchange

You understood this too.

For example:

```text
TSE/JPX ─────► TSE Gateway ─────┐
                                │
NASDAQ ─────► NASDAQ Gateway ──┤
                                ├──► Internal Trading System
NYSE ───────► NYSE Gateway ────┘
```

But you're absolutely right:

> "There are only single gateways, so we need multiple gateways for each."

Yes.

The diagram was showing **logical separation**, not necessarily the final HA architecture.

A real architecture could be:

```text
                    TSE
                     │
              ┌──────┴──────┐
              ▼             ▼
           TSE-GW-A       TSE-GW-B
              │             │
              └──────┬──────┘
                     │
                     ▼
               Internal System
```

And separately:

```text
                  NASDAQ
                    │
             ┌──────┴──────┐
             ▼             ▼
          NASDAQ-A      NASDAQ-B
```

This gives us **exchange isolation + redundancy**.

That's often a very sensible architecture because each exchange has its own protocol and behavior.

---

# 7. Design F — Primary / Secondary / Recovery feeds

This is probably the biggest thing you were asking about.

You asked:

> "Are primary, secondary and recovery the same market data or different?"

Think of them as **different delivery paths for the same underlying market-data information**, not necessarily three completely different markets.

For example:

```text
                 Exchange
                    │
          ┌─────────┴─────────┐
          │                   │
     Primary Feed        Secondary Feed
          │                   │
          ▼                   ▼
       Gateway A           Gateway B
```

The exchange may provide redundant feeds.

For example:

```text
Primary:
1, 2, 3, 4, 5, 6, 7...

Secondary:
1, 2, 3, 4, 5, 6, 7...
```

They carry essentially the **same market events**, but through independent paths.

Why?

Because the network can fail.

---

## Example

Suppose:

```text
Primary feed:

1001
1002
1003
1004
1005
1006
```

But Gateway A receives:

```text
1001
1002
1003
1005
1006
```

It notices:

```text
1003 → 1005
       ↑
    1004 missing
```

That's a **sequence gap**.

Instead of immediately panicking, it can use the secondary feed:

```text
Secondary:

1001
1002
1003
1004
1005
1006
```

It gets:

```text
1004
```

Now the gateway can reconstruct the complete sequence.

---

# 8. What is a recovery feed then?

Recovery is slightly different.

Think of it as:

> "I missed something. Give me the missing messages."

For example:

```text
Live feed:

1001
1002
1003
1005
1006
```

Gateway detects:

```text
Expected 1004
Received 1005

GAP!
```

It can request:

```text
"Please give me sequence 1004."
```

Recovery service responds:

```text
1004
```

Then:

```text
1001
1002
1003
1004  ← recovered
1005
1006
```

So conceptually:

| Feed | Purpose |
|---|---|
| Primary | Normal live market data |
| Secondary | Redundant live market data |
| Recovery | Retrieve missing data after a gap |

The exact mechanisms depend on the exchange.

---

# 9. And this explains why UDP is useful

Now you can see the whole picture.

Imagine the exchange has:

```text
             Exchange
                 │
        UDP multicast
                 │
        ┌────────┴────────┐
        ▼                 ▼
    Gateway A          Gateway B
    Primary             Secondary
```

Multicast is excellent because the exchange can efficiently distribute the same market data to many receivers.

But UDP doesn't guarantee delivery.

So the application uses:

```text
Sequence numbers
       ↓
Detect gap
       ↓
Secondary feed / recovery
       ↓
Restore missing message
```

This is a very important market-data architecture concept.

---

# 10. So don't think "load balancer" first

Your understanding here is also good.

For normal web applications:

```text
Client
   │
   ▼
Load Balancer
   │
 ┌─┴────┐
 ▼      ▼
Server Server
```

Perfectly normal.

But for ultra-low-latency market data, we don't necessarily want:

```text
Exchange
   │
   ▼
Load Balancer
   │
 ┌─┼─┐
 ▼ ▼ ▼
GW GW GW
```

because the extra component can introduce:

- latency
- jitter
- packet-processing overhead
- another failure point
- complexity around multicast

Instead, we often distribute the feed using **network/multicast architecture or deliberate partitioning**.

---

# The most important mental model

You can actually organize all these designs into **three separate questions**:

### Question 1 — "What if my gateway dies?"

That's **redundancy / failover**.

```text
Gateway A
   ↓
Gateway B
```

---

### Question 2 — "What if one gateway can't handle the traffic?"

That's **scaling / load distribution**.

```text
             Exchange
              /     \
             ▼       ▼
           GW-A    GW-B
          A-M      N-Z
```

---

### Question 3 — "What if I lose some packets?"

That's **feed redundancy / recovery**.

```text
Primary ───────►
                Gateway
Secondary ─────►
                │
Recovery ──────►
```

These are **three different problems**.

And in a real production system, you can solve all three together.

---

## A realistic combined architecture

This is closer to the mental picture I want you to have for the Xyzxyz interview:

```text
                         EXCHANGE
                            │
                 ┌──────────┴──────────┐
                 │                     │
            Primary Feed          Secondary Feed
                 │                     │
          ┌──────┴──────┐       ┌──────┴──────┐
          ▼             ▼       ▼             ▼
       GW-A            GW-B    GW-C          GW-D
       A-M             N-Z     A-M backup     N-Z backup
          │             │       │             │
          └──────┬──────┘       └──────┬──────┘
                 │                     │
                 └──────────┬──────────┘
                            ▼
                   Internal Market Data
                            │
                            ▼
                     Trading System
                            │
                         Strategy
                            │
                           Risk
                            │
                      Order Gateway
                            │
                            ▼
                         EXCHANGE
```

Now you can see that **"multiple gateways" does not automatically mean load balancing**.

They might exist for:

- **HA** → A/B backup
- **Scaling** → A handles A-M, B handles N-Z
- **Feed redundancy** → primary/secondary
- **Exchange isolation** → separate gateway per venue
- **Recovery** → fill sequence gaps

That's the foundation. Once this is clear, the next useful step is to understand **exactly how Gateway A and B decide who is active, how sequence numbers prevent duplicates, and what happens at the exact millisecond Gateway A dies**. That's where the C++/multithreading part becomes interesting.

<!-- source: raw/2026-09-18_xyzxyz_quant_interview_preparation.md | USER #113 | lines 24346-24371 -->
## USER #113

“The JD says developers work closely with quants. Suppose I develop a new statistical signal and give you the mathematical logic. How would you take that from my prototype into a production C++ trading system?”

how give me quick answer

## ASSISTANT

A concise senior-level answer:

> “First, I would work with the quant to clearly understand the signal—its inputs, mathematical logic, expected outputs, edge cases, and how it should behave with real market data.
>
> Then I would create a clean C++ implementation and validate it against the quant's prototype using the same historical/test datasets to make sure both produce equivalent results.
>
> After correctness is established, I'd integrate it into the existing trading pipeline, paying attention to ownership, threading, synchronization and how market data reaches the signal.
>
> Since this is latency-sensitive, I'd then measure rather than prematurely optimize—looking at execution latency, allocations, cache behavior and contention, and optimize where necessary.
>
> Finally, I'd add unit/integration tests, monitoring and appropriate logging, test failure scenarios, and follow the normal review and controlled deployment process. After deployment I'd monitor both technical behavior and, together with the quant, whether the signal behaves as expected.”

Easy sequence to remember:

**Understand → Implement → Validate against prototype → Integrate → Measure/Optimize → Test → Deploy → Monitor**

The **“validate C++ results against the quant prototype”** part is particularly important. It shows you understand that translating mathematical research code into fast C++ isn't enough—the production implementation must preserve the quant's intended behavior.

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #223 | lines 16756-16819 -->
## USER #223

execution algorithm is basically trying to execute the order as fast as possible to compete with the competitors.....I don't know

## ASSISTANT

This one we should fix before the interview. ⚠️ And it's understandable because your background isn't finance.

**“As fast as possible” is not generally the objective.** Sometimes urgency matters, but an execution algorithm usually tries to achieve **good execution quality while balancing competing costs and constraints**.

Suppose a client wants to buy **1,000,000 shares**. If we immediately send an aggressive order for all 1M shares, we may consume available liquidity at progressively worse prices:

```text
Ask

¥100.00 →  50k shares
¥100.01 → 100k
¥100.02 → 150k
¥100.05 → 300k
...
```

Buying everything immediately can **walk the book**, create market impact, reveal our trading intention, and result in a worse average execution price.

An execution algorithm therefore makes decisions such as:

> How much should I trade now? Should I wait for more liquidity? Should I trade aggressively or passively? At what price? On which venue? How do I balance execution price, market impact, risk of not completing the order, and the client's constraints?

Different strategies make different trade-offs. For example, VWAP-style execution may try to distribute execution in relation to expected market volume, whereas a more urgent strategy may accept greater market impact to reduce the risk of remaining unexecuted.

For your interview, a good 30-second answer would be:

> “My understanding is that the execution algorithm isn't necessarily trying to trade as fast as possible. It is trying to execute the client's parent order with good execution quality while considering liquidity, market impact, price, urgency and completion risk. Sending a large order immediately could move the market against us and expose our intention, so the algorithm may divide it into child orders and continuously decide when, where, how much and at what price to trade based on current market conditions.”

That's enough business knowledge for a C++ developer.

### One concept you should know: parent vs child order

```text
Client:
BUY 1,000,000 shares
        ↓
   Parent Order
        ↓
 Execution Algorithm
        ↓
 ┌──────┼──────┬──────┐
50k    30k    80k    40k ...    ← Child Orders
 ↓      ↓      ↓      ↓
market / venues / different times
```

Your software is essentially helping make those execution decisions safely and quickly.

This is one of the few remaining areas where I'd spend some time because **Henry and Yohei are business-side quants responsible for code that makes these decisions**. They could easily ask why their system exists, not just how `std::atomic` works. memcite

### Question 16 — continue on their business

Henry follows up:

> “Okay. Suppose our algorithm is buying a large quantity of a stock. What is the difference between placing a **passive order** and an **aggressive order**, and what trade-off are we making?”

Do you know this one?

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #262 | lines 20693-20931 -->
## USER #262

I think we basically need to create a mechanism to identify acknowledgement and send message somehow together with the serial number. For example, serial number is same, type is sent or acknowledgement in the message. Once we connected, we will try to analyze whether the technology will be resent by the connector.

## ASSISTANT

You're going in the **correct direction**: application-level request ID/sequence + acknowledgement + reconciliation after reconnect. Let's build it carefully because this is a very important mission-critical concept.

The first thing you should say in the interview is:

> **“After the disconnect, I cannot determine from TCP alone whether request 5001 was processed by the remote system.”**

There are at least two possibilities:

```text id="3mbyzy"
CASE A

Us                         Remote
5001 ─────────────────────→
                            process 5001
                            send ACK
                 X ←──────── ACK lost
connection drops

Result: 5001 WAS processed
```

versus:

```text id="m0ubxs"
CASE B

Us                         Remote
5001 ───────── X
connection drops

Result: 5001 was NOT processed
```

From our application's perspective:

```text id="74k9r8"
send succeeded
no ACK
connection lost
```

can be compatible with both situations.

Therefore:

\[
\boxed{\text{No ACK} \neq \text{request was not processed}}
\]

That's the core problem.

### Your request-ID idea solves the next part

Give every logical request a unique ID:

```text id="s96b06"
Request {
    requestId = 5001
    type      = ...
    payload   = ...
}
```

The remote side must also understand that ID.

Then it can remember:

```text id="9lsp45"
5000 → processed
5001 → processed
5002 → ...
```

After reconnecting, we need **application-level reconciliation**.

Conceptually:

```text id="n41l2z"
Reconnect
   ↓
establish/recover session
   ↓
"What happened to request 5001?"
   ↓
┌────────────────────────────┐
│ Remote: 5001 processed     │
│                            │
│ → don't execute again      │
│ → recover result/state     │
└────────────────────────────┘

OR

┌────────────────────────────┐
│ Remote: 5001 not processed │
│                            │
│ → safely resend 5001       │
└────────────────────────────┘
```

Now your “serial number” idea becomes useful.

### Another powerful mechanism: deduplication

Suppose the protocol allows us simply to resend:

```text id="6azmzc"
Request ID = 5001
```

The receiver can do:

```text id="mrvav1"
if 5001 already processed:
    DO NOT execute again
    return previous result / acknowledgement

otherwise:
    execute
    remember 5001
    acknowledge
```

So:

```text id="vs5bdj"
5001 → execute
5001 → duplicate → don't execute again
5001 → duplicate → don't execute again
```

This is essentially **idempotency/deduplication at the application level**.

But the deduplication state itself must survive whatever failures the requirements demand; otherwise the receiver could forget that `5001` was already processed.

### Request state on our side

I would model explicit states:

```text id="ewt9gc"
CREATED
   ↓
SENT / IN-FLIGHT
   ↓
ACKNOWLEDGED
   ↓
COMPLETED
```

If connection disappears while:

```text id="epg37r"
5001 = IN-FLIGHT
```

don't change it to:

```text id="tyq5ve"
FAILED / NOT SENT
```

Instead:

```text id="z0bb9f"
5001 = UNKNOWN / PENDING RECONCILIATION
```

because that's the truth.

That distinction is very important in mission-critical software.

---

### One correction to your answer

You said something like:

> “Once reconnected we'll resend based on the serial number.”

Don't immediately resend unless the protocol guarantees deduplication/idempotency.

Instead:

```text id="15rwo8"
disconnect
    ↓
mark outstanding request uncertain
    ↓
reconnect/session recovery
    ↓
reconcile
    ↓
resend only when safe
```

Or if the protocol explicitly provides safe duplicate detection:

```text id="fbqkw5"
resend same request ID
        ↓
receiver deduplicates
```

Both are valid protocol designs.

---

## Interview-quality answer

You could answer in about a minute:

> “The first thing I'd recognize is that successful `send()` only tells me the bytes were accepted by my local TCP stack; it doesn't prove the remote application processed the request. If the connection drops before the application acknowledgement, request 5001 has an uncertain state.
>
> I'd therefore use an application-level unique request or sequence ID and track request states such as created, in-flight, acknowledged and completed. On disconnect, outstanding requests become pending reconciliation rather than automatically failed.
>
> After reconnecting I'd use the protocol's session/recovery mechanism to determine which requests were processed. If the remote system supports deduplication, I can resend the same request ID safely and it must not execute it twice. Otherwise I'd reconcile its state before deciding whether to resend.
>
> The important point is that I wouldn't blindly resend just because I didn't receive an ACK, because the request may already have been processed.”

That's exactly the kind of reasoning they mean by **mission-critical application design**.

### One follow-up before we close Q6

Yohei asks:

> “Fine. But our process itself can also crash—not just the TCP connection.
>
> When it restarts, all your in-memory states like `IN_FLIGHT` and `UNKNOWN` are gone.
>
> **How would you recover then?**”

Think about what information would need to survive a process restart.

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #263 | lines 20932-20985 -->
## USER #263

i will prepare the state in somewhere which persist even the process is die and canreload

## ASSISTANT

Exactly. That's the key. ✅

If recovery across **process crashes** is a requirement, critical state cannot exist only in RAM.

Conceptually:

```text id="a14bzx"
Request 5001
    ↓
persist enough recovery state
    ↓
send
    ↓
process crashes 💥
    ↓
restart
    ↓
load recovery state
    ↓
5001 was IN_FLIGHT / unresolved
    ↓
reconnect + reconcile
```

Persistence could be a durable journal/WAL, database, or another persistence mechanism depending on latency/durability requirements.

One subtle but important point: the ordering of **persist vs send** matters. If you send first and crash before recording that request `5001` existed, after restart you may have no knowledge of an action the remote side potentially executed. A robust protocol has to reason carefully about those failure windows.

For this interview, you don't need to design a database. The key sentence is:

> “If recovery across process failure is required, I would persist the minimum recovery state before the external action reaches a point where it can become externally visible, then after restart reload unresolved requests and reconcile them with the remote system.”

Good.

**Q6 — Ambiguous TCP failure / idempotency / recovery: ✅**

Our tracker is now:

**Q1** Burst handling ✅  
**Q2** 10k TCP/epoll ✅  
**Q3** Shared-state concurrency ✅  
**Q4** Deterministic memory management ✅  
**Q5** Production latency debugging ✅  
**Q6** Failure/recovery correctness ✅  
**Q7–Q10** remaining

You've been going for a while, so for Q7 I'd choose something that tests **C++ design/lifetime/concurrency together**, rather than another large distributed-system architecture.

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #74 | lines 7344-7428 -->
## USER #74

Order gateway is firs of all should make tcp connection with exchange as this should not be missed.....order generally send the bid and ask to the exchange which acknowledge and once completed it revert back the response completed or not......it keep the socket active even after days or years if bid is still there

## ASSISTANT

Good — you have the **main communication idea**, but there are a couple of important corrections for the interview.

### What you got right

- The order gateway maintains a **persistent connection** to the exchange.
- Orders are sent to the exchange through that connection.
- The exchange sends responses back.
- The gateway needs to handle those responses and communicate them back to the trading system.

### Two important corrections

**1. Orders are not usually “bid and ask.”**

An order is something like:

> BUY 100 @ ¥100

or

> SELL 200 @ ¥101

**Bid/ask** describes the two sides of the order book.

**2. The TCP connection isn't kept alive because an individual bid remains open.**

The connection is normally kept established because the **gateway needs continuous communication with the exchange**.

An order can remain open in the exchange's order book even if the connection later drops. The gateway would then reconnect and perform whatever **order/session recovery** the exchange protocol requires.

Also, TCP itself gives reliable delivery of bytes, but the **exchange's application protocol** is responsible for things like:

- order acknowledgement
- reject
- execution/fill
- cancel acknowledgement
- sequence numbers
- session recovery

### Simple architecture

```text
Trading Strategy
       |
       | Order: BUY 100 @ 100
       v
Order Gateway
       |
       | TCP
       v
Exchange
       |
       | ACK / Reject / Execution
       v
Order Gateway
       |
       v
Trading System
```

### Next interview question

Suppose the strategy sends:

> **BUY 100 @ ¥100**

The exchange replies:

> **Order Accepted**

Then later:

> **Execution: 40 shares filled**

Then later:

> **Execution: remaining 60 shares filled**

**What should the order gateway do with these three messages?**

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #75 | lines 7429-7481 -->
## USER #75

order accepted notified to the trading system even all of them notified to the trading system. trading system will chnage the money or quantity according to sell and buy respectively.

## ASSISTANT

Yes, the **main idea is correct**: the gateway forwards the exchange's order/execution events to the trading system.

One refinement: the gateway generally shouldn't be responsible for deciding how the strategy's **money/position logic** changes. Its primary job is communication and order-state handling.

For example:

```text
Strategy
   |
   | BUY 100 @ 100
   v
Order Gateway
   |
   | Order
   v
Exchange
   |
   | Accepted
   v
Order Gateway ---> Trading System
   |
   | Fill 40
   v
Trading System
   |
   | Fill 60
   v
Trading System
```

The trading system can then update things such as:

- **remaining order quantity:** 100 → 60 → 0
- **filled quantity:** 0 → 40 → 100
- **position:** +40 → +100
- cash/exposure according to the trading system's accounting rules.

The gateway should preserve important information such as **order ID, execution quantity, price, exchange status, and sequence/order of events**.

### One important distinction for the interview

**Order Gateway ≠ Market-Data Gateway**

Now tell me the difference:

> If both gateways communicate with the exchange, **why do we need two different gateways?**

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #76 | lines 7482-7527 -->
## USER #76

one is to receive the market data which is huge then multicase udp is generally used with sequence recovery mechanishm, on the other hand after receiving the data strategy then order -> order gateway (tcp connection to buy and sell) with exchange.....

## ASSISTANT

Exactly. That's the key distinction. ✅

Your explanation is interview-ready with one small wording improvement:

| | Market-Data Gateway | Order Gateway |
|---|---|---|
| Direction | Exchange → Trading system | Trading system ↔ Exchange |
| Typical protocol | UDP multicast | TCP/session-based protocol |
| Data | Huge stream of market updates | Individual orders/responses |
| Reliability | Application handles sequence/gap recovery | Reliable/session protocol + application-level recovery |
| Example | Trade, quote, book update | New order, cancel, reject, execution |

The important architectural reason is:

> **Market data is a high-volume broadcast stream where low latency and throughput are critical, so multicast UDP is commonly used. Orders are individual transactions where reliable delivery, acknowledgements, and session state are critical, so a reliable connection such as TCP is commonly used.**

One nuance: don't say **“UDP means no recovery.”** Say **“the application implements recovery using sequence numbers, redundant feeds, snapshots, or a recovery channel.”**

---

## Next: Bursts

Now let's move into the performance section.

Imagine the exchange normally sends:

```text
10,000 market-data messages/sec
```

But suddenly, during a very active market event:

```text
500,000 messages/sec
```

arrive for a short period.

**What problems could this burst cause in our market-data gateway, and what would you do to handle it?**

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #77 | lines 7528-7601 -->
## USER #77

Does order gateway make epoll as it can make many events on different stocks?

## ASSISTANT

It **can use `epoll`**, but the reason is not really “many events on different stocks.”

Think about what `epoll` monitors: **file descriptors/sockets**, not stocks or orders.

For example:

```text
Exchange
   |
   | TCP connection
   v
Order Gateway
   |
   +-- socket FD 10  <--- exchange connection
   |
   +-- socket FD 11  <--- another exchange/session
   |
   +-- socket FD 12  <--- another connection
```

If the gateway has many network connections, `epoll` can monitor them efficiently.

### But a typical order gateway may have very few connections

For example:

```text
Trading System
      |
      | connection
      v
Order Gateway
      |
      | TCP session
      v
Exchange
```

If there are only 1–few important sockets, `epoll` may provide little benefit. A simple blocking/nonblocking socket or another I/O mechanism could be sufficient.

Also, **many orders for different stocks do not automatically mean many sockets**.

You could have:

```text
          BUY AAPL
          BUY MSFT
          SELL Toyota
          BUY Sony
              |
              v
       Same order-gateway
              |
              v
        Same TCP session
              |
              v
           Exchange
```

The orders can all travel through the **same TCP connection**.

So the interview answer is:

> “An order gateway can use epoll if it manages many network sockets or sessions. But epoll monitors sockets/file descriptors, not individual stocks or orders. Multiple orders can share the same TCP connection.”

And this distinction is actually useful for your **next performance topic: bursts**. A burst of 500,000 market-data messages doesn't necessarily mean 500,000 sockets—it can be a huge number of messages arriving through **one multicast socket**.

