# N02 udp

Grouped verbatim from 17 exchanges in 4 source chat(s):

- raw/2026-09-09_string_view_modification.md (1)
- raw/2026-09-24_continue_tcp_learning.md (12)
- raw/2026-09-25_continue_day_5_interview_practice.md (3)
- raw/2026-09-25_multicast_learning_continuation.md (1)

<!-- source: raw/2026-09-09_string_view_modification.md | USER #7 | lines 1383-1514 -->
## USER #7

game rendering work on udp or tcp

## ASSISTANT

If you mean **online multiplayer games**, the answer is: **usually both UDP and TCP, but for different purposes.**

### 🎮 Game networking

```text
                Game Server
                /         \
             UDP           TCP
              │             │
        gameplay data    reliable data
              │             │
        ┌─────┴─────┐   ┌───┴────┐
        │           │   │        │
     position    shooting  login  chat
     movement    actions   data   etc.
```

### UDP — usually for real-time gameplay

Things like:

- Player position
- Movement
- Rotation
- Shooting
- Enemy positions
- Physics updates

Why?

Suppose you're moving:

```text
packet 100 → position A
packet 101 → position B
packet 102 → position C
packet 103 → position D
```

If packet 101 is lost, you generally **don't want to wait for it**.

You already have:

```text
A → [missing] → C → D
```

So just continue with C/D.

UDP gives you lower overhead and avoids TCP's retransmission/head-of-line blocking behavior.

---

### TCP — reliable information

Things where losing data is unacceptable:

```text
Login
Account information
Inventory
Purchase
Chat
Game configuration
```

If you send:

```text
"Player bought sword"
```

you don't want that packet disappearing.

TCP handles reliable, ordered delivery.

---

### But one important correction

**Rendering itself doesn't use UDP or TCP.**

Rendering happens locally:

```text
Network
   ↓
Game state
   ↓
Game engine
   ↓
CPU/GPU
   ↓
Rendering
   ↓
Screen
```

For example:

```text
        UDP
         ↓
Server ─────────→ Client
                    ↓
              player position
                    ↓
                 Game Engine
                    ↓
                   GPU
                    ↓
                 Rendering
```

So UDP/TCP are about **communication**, not rendering.

### And this connects nicely to your exchange question

The underlying principle is similar:

**Real-time data where old information quickly becomes useless → UDP can be advantageous.**

**Data where reliability/order is essential → TCP is useful.**

That's why you see UDP commonly in **real-time game state/market-data-style systems**, while TCP is common for **reliable control/order/session traffic**.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #48 | lines 7882-8009 -->
## USER #48

Okay UDP -> as TCP is reliable and ordered. UDP is best effort and ordered....Package can lost..but we have mechanism to retrive the package we we can add separately, TCP handles them by default

## ASSISTANT

You're mostly correct. 👍 One correction:

> **UDP is best-effort and *not ordered*.**

You correctly identified that UDP can lose packets and that reliability/recovery can be added by the application.

### TCP vs UDP — simple mental model

```text
TCP
Client ───────────────→ Server
      reliable
      ordered
      byte stream
      retransmission
      flow control
      congestion control
```

TCP handles these mechanisms for you.

With UDP:

```text
Client ── packet A ──→
Client ── packet B ──→
Client ── packet C ──→ Server
```

The network can deliver:

```text
A, C
```

and lose `B`.

Or:

```text
C, A, B
```

Or potentially duplicate a datagram.

UDP itself does **not** fix any of that.

If your application needs reliability/order, you can build it yourself:

```text
UDP
 ↓
application protocol
 ↓
sequence number
ACK
retransmission
ordering
gap detection
```

That's actually very relevant to **market-data systems**.

For example:

```text
Packet 100
Packet 101
Packet 103
```

Application sees:

```text
100 → 101 → 103
           ↑
         gap!
```

It can then request/recover packet `102` using an exchange-specific recovery mechanism.

### One more important difference

UDP **preserves datagram boundaries**.

If the sender does:

```cpp
sendto(fd, "HELLO", 5, ...);
sendto(fd, "WORLD", 5, ...);
```

the receiver gets **two datagrams**, not an arbitrary TCP-style byte stream.

So:

```text
TCP → byte stream → no message boundaries
UDP → datagrams   → boundaries preserved
```

That's a very important interview point.

### Your turn

Suppose the sender does:

```text
send UDP datagram: "HELLO"
send UDP datagram: "WORLD"
```

Can the receiver's first `recvfrom()` return:

```text
"HELLOWORLD"
```

as one combined UDP message?

Why or why not?

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #49 | lines 8010-8160 -->
## USER #49

No they work on datagrams and have boundary....Only Hello or eirther World can receive in recvfrom().....
Also i wnat to know that application sender to application receiver nothing change it behave similar wat. but apllication who receive can set some recovery mechanishm right?

## ASSISTANT

Exactly. ✅ Your first answer is correct.

If the sender does:

```cpp
sendto(..., "HELLO", 5, ...);
sendto(..., "WORLD", 5, ...);
```

the receiver gets **separate UDP datagrams**:

```text
recvfrom() → "HELLO"
recvfrom() → "WORLD"
```

It won't combine them into `"HELLOWORLD"` as one UDP datagram.

---

And yes, your second understanding is also correct.

From the **application's perspective**, the basic path still looks similar:

```text
Client application
       ↓
    socket
       ↓
   OS/network
       ↓
    network
       ↓
   OS/network
       ↓
Server socket
       ↓
Server application
```

The major difference is what the transport protocol gives you.

### TCP

```text
Client application
       ↓
      TCP
       ↓
 reliability
 ordering
 retransmission
 flow control
 congestion control
       ↓
Server application
```

The application gets a reliable ordered byte stream.

### UDP

```text
Client application
       ↓
      UDP
       ↓
 datagram delivery
 boundaries
 checksum/error detection
       ↓
Server application
```

UDP doesn't provide TCP's reliability machinery.

So the **receiving application can absolutely build its own recovery mechanism**.

For example:

```text
UDP packet
   ↓
sequence number = 100
   ↓
receive

UDP packet
   ↓
sequence number = 101
   ↓
receive

UDP packet
   ↓
sequence number = 103
   ↓
GAP detected! 102 missing
   ↓
application recovery mechanism
   ↓
request/recover 102
```

This is actually a common pattern in **high-performance market-data systems**:

```text
UDP multicast
      ↓
market-data gateway
      ↓
sequence checking
      ↓
gap?
  ↙       ↘
no         yes
 ↓          ↓
process    recovery
           ↓
        snapshot/replay
```

The important thing is:

> **UDP itself does not know that packet 102 is missing. Your application/protocol must define what sequence 102 means and how recovery works.**

And one nuance: the **sender doesn't necessarily need to participate in recovery**. The exchange may provide a separate TCP recovery service, snapshot service, or retransmission channel. That's something we'll cover when we reach **market-data recovery**.

### UDP so far

You've got:

- ✅ Connectionless
- ✅ Datagrams
- ✅ Datagram boundaries preserved
- ✅ No guaranteed delivery
- ✅ No guaranteed ordering
- ✅ No TCP-style retransmission
- ✅ Application can implement recovery/order detection

Next important UDP topic:

**What exactly does `sendto()` / `recvfrom()` do, and what does “connectionless” actually mean?**

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #50 | lines 8161-8280 -->
## USER #50

sentto send the complete datagram and recvfrom receive a complete datagram......connectionless means connection is relied on IP and port, no acknowledges for connection and data receive will be returned back

## ASSISTANT

You're mostly right. **`sendto()` / `recvfrom()` part is correct.** The definition of *connectionless* needs one correction.

### `sendto()` / `recvfrom()` ✅

If you do:

```cpp
sendto(fd, "HELLO", 5, ...);
```

UDP treats that as **one datagram**.

On the receiver:

```cpp
recvfrom(fd, buffer, sizeof(buffer), ...);
```

you receive **one datagram** (subject to buffer-size/truncation details).

So unlike TCP:

```text
TCP:
send("HELLO")
send("WORLD")
        ↓
recv() might get "HELLOWORLD"

UDP:
sendto("HELLO")
sendto("WORLD")
        ↓
recvfrom() → "HELLO"
recvfrom() → "WORLD"
```

---

### Connectionless — correction 🟨

You said:

> "connection is relied on IP and port"

The better way to say it is:

> **UDP does not establish a connection before sending data. Each datagram contains addressing information (IP + port), so it can be sent directly to the destination.**

There is no TCP-style:

```text
SYN
SYN-ACK
ACK
```

before sending data.

For example:

```text
Client                         Server

sendto(IP=Server, port=5000)
       |
       |-------- UDP datagram -------->
       |
       |<------- UDP datagram ---------
```

The server can simply receive the datagram.

### And this part:

> "no acknowledges for connection and data receive will be returned back"

Almost. **UDP itself does not send an ACK saying the data was received.**

If you want:

```text
Client → DATA → Server
Client ← ACK  ← Server
```

your **application protocol** can implement that.

For example:

```text
UDP
  ↓
Your application protocol
  ↓
sequence number + ACK + retransmission
```

But UDP itself doesn't provide those mechanisms.

---

### One very important interview sentence

> **UDP is connectionless because it doesn't establish or maintain a transport-level connection before exchanging datagrams; each datagram is independently addressed and delivered on a best-effort basis.**

And one subtle point: a UDP socket **can be `connect()`-ed** in the API, but that does **not turn UDP into TCP** or create a TCP-like connection/handshake. We'll cover that when we discuss sockets.

### Next question

Why might a **market-data system** prefer UDP/multicast even though UDP can lose packets?

Think from the perspective of **many receivers + latency** rather than reliability.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #51 | lines 8281-8313 -->
## USER #51

market data volume is very high and in order to work quickly we need to data quickly. packet loss is handled by other mechanishm generally by using sequence number...Is we dela in market data that there will be delay in strategy and oder which is not acceptable

## ASSISTANT

Yes — your core idea is correct. I would just make it more precise for an interview.

A stronger answer would be:

> **“Market-data volume can be very high, and many receivers may need the same feed with very low latency. UDP, especially multicast, allows the feed to be distributed efficiently without maintaining a separate TCP stream to every receiver. UDP itself does not provide reliability, so the application typically uses sequence numbers to detect gaps and a separate recovery mechanism to request missing data or obtain a snapshot.**
>
> **For trading systems, unnecessary transport-level retransmission or delay can make market information stale, which can delay strategy decisions and order generation. So the design often prioritizes fast delivery of the live feed, while handling packet loss separately through recovery.”**

One important correction: **don't say packet loss is simply “handled by sequence numbers.”** Sequence numbers **detect** the loss; another mechanism must **recover** the missing data.

And your point about delay is good, but phrase it as **stale market data can delay or affect strategy decisions**, rather than saying UDP is inherently faster.

### UDP topic — next question

Suppose the exchange sends:

```text
Packet 100
Packet 101
Packet 103
Packet 104
```

Your market-data gateway receives these packets.

**How would the gateway know that Packet 102 is missing, and what would you do after detecting the gap?**

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #66 | lines 9815-9854 -->
## USER #66

Okay, keep driving me with the differences questions to refresh everything on tcp udp

## ASSISTANT

Perfect. Let's do this as a **rapid interview refresh**, one question at a time. I'll correct you where needed and keep moving.

### TCP vs UDP — Question 1

You have:

```text
Client → Server
```

The Client does:

```cpp
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
```

#### TCP

What can the Server observe through `recv()`?

#### UDP

If the Client does:

```cpp
sendto(fd, "HELLO", 5, ...);
sendto(fd, "WORLD", 5, ...);
```

what can the Server observe through `recvfrom()`?

**Explain the key difference in terms of message boundaries.**

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #67 | lines 9855-9975 -->
## USER #67

recv() -> can observe any number of byte in one go but in reliable and ordered way. example "HELLOW"
recvfrom() -> will observe any of the datagram -> with best effort, not ordered and not reliable.
Example: "HELLO" , "HELO", "WORD" etcc...

## ASSISTANT

Good. **TCP part is exactly right.** For UDP, one small correction.

### TCP ✅

Two sends:

```text
send("HELLO")
send("WORLD")
```

The receiver could see:

```text
recv() → "HELLOWORLD"
```

or:

```text
recv() → "HELLO"
recv() → "WORLD"
```

or even:

```text
recv() → "HEL"
recv() → "LOWO"
recv() → "RLD"
```

TCP gives you a **reliable, ordered byte stream**, but **no message boundaries**.

---

### UDP — small correction

You said:

> `"HELLO", "HELO", "WORD"`

`"HELO"` isn't quite right because UDP doesn't normally modify the contents of a successfully delivered datagram.

If the sender does:

```text
sendto("HELLO")
sendto("WORLD")
```

the receiver can get:

```text
recvfrom() → "HELLO"
recvfrom() → "WORLD"
```

or potentially:

```text
recvfrom() → "WORLD"
recvfrom() → "HELLO"
```

or one datagram can be **lost entirely**:

```text
recvfrom() → "HELLO"
```

But it won't normally turn `"HELLO"` into `"HELO"` due to UDP's lack of reliability. Corruption is handled by the UDP/IP checksum mechanisms; a corrupted datagram is generally discarded rather than delivered as altered application data.

### Key distinction

```text
TCP:
"HELLO" + "WORLD"
        ↓
continuous BYTE STREAM
        ↓
boundaries disappear

UDP:
"HELLO" + "WORLD"
        ↓
DATAGRAM  DATAGRAM
        ↓
boundaries preserved
```

### Question 2 — reliability

Suppose:

```text
Client → Server
```

The Client calls:

```text
TCP: send("HELLO")
```

and then the Client's `send()` returns successfully.

**Does that mean the Server application has already received `"HELLO"`?**

And what about UDP?

Give me the difference.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #68 | lines 9976-10085 -->
## USER #68

Does that mean the Server application has already received `"HELLO"`? -> No it's a byte based transmission the acknowlede one before the ACknowlege number is confirmed once acknowledged.

UDP -> whole datagram can be lost no garantee

## ASSISTANT

Good on the **UDP conclusion**, but there's one important TCP correction.

### TCP

`send()` returning successfully **does not mean the server application has received the data**.

It generally means the **local TCP stack accepted the bytes into its send path/buffer**.

For example:

```text id="t4m7qk"
Client application
      |
   send()
      |
      v
Client kernel TCP
      |
   network
      |
      v
Server kernel TCP
      |
   recv()
      |
      v
Server application
```

The TCP ACK is also **not an application-level acknowledgement**.

If the server sends:

```text id="x4k7vq"
ACK = 105
```

that means, roughly:

> "I have received all bytes through sequence 104 and am expecting byte 105."

It does **not** mean:

> "My application has processed those bytes."

So:

```text
send() successful
       ≠
server application received
       ≠
server application processed
```

That's an important distinction for interviews.

### UDP

Your answer is correct:

```text id="4t3q7w"
sendto()
   ↓
local UDP/IP stack
   ↓
network
   ↓
??? 
```

The datagram may be:

- delivered,
- lost,
- duplicated,
- reordered.

There is **no built-in UDP ACK/retransmission mechanism**.

---

### Question 3 — ordering

Suppose the client sends:

```text id="a3v8cy"
TCP:
A
B
C
D
```

Packet containing `B` is lost, but `C` and `D` arrive at the server.

**What does the server application receive?**

And compare that with UDP.

Think specifically about **TCP's ordering guarantee and what happens to C/D while B is missing.**

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #69 | lines 10086-10183 -->
## USER #69

That's what i said i not mentioned theaplication later does I? By the way when send receive success?

## ASSISTANT

Yes — you're right. You said **“acknowledged”**, not that the application processed it. I added a distinction you weren't claiming. 👍

### When is `send()` successful?

For TCP:

```cpp
ssize_t n = send(fd, buffer, len, 0);
```

If:

```text
n == len
```

it means the local TCP stack accepted all `len` bytes for sending.

It **does not mean**:

```text
Server received them
```

If:

```text
0 < n < len
```

then it was a **partial send** — only `n` bytes were accepted, and the application must send the remaining bytes.

If:

```text
n == -1
```

then the send failed (with details in `errno`; `EAGAIN/EWOULDBLOCK` is possible for non-blocking sockets).

### When is `recv()` successful?

For TCP:

```cpp
ssize_t n = recv(fd, buffer, size, 0);
```

If:

```text
n > 0
```

the local kernel has provided `n` bytes to the application.

If:

```text
n == 0
```

the peer has performed an orderly shutdown of its sending direction.

If:

```text
n == -1
```

it's an error; on a non-blocking socket, `EAGAIN/EWOULDBLOCK` means **no data available right now**.

### And your original ACK point

TCP:

```text
Client send()
    ↓
Client TCP
    ↓
Server TCP receives bytes
    ↓
Server sends ACK
```

The ACK confirms receipt of bytes **by the TCP receiver**, not necessarily that the server application has called `recv()` or processed them.

Now let's go back to the question I asked:

**B is lost, C and D arrive. What does the TCP application receive, and what happens to C/D until B arrives?**

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #70 | lines 10184-10243 -->
## USER #70

Nothing, C and D stays in receive buffer but not valid for passing to application layer

## ASSISTANT

Exactly. ✅ That's the key TCP ordering behavior.

```text id="q7f8km"
Sender:
A  B  C  D
   ↓
B is lost

Receiver TCP:
A ✓
B ✗
C ✓ → buffered
D ✓ → buffered

Application:
A → available
C/D → NOT delivered yet
```

Once B is retransmitted:

```text id="e4m1av"
B arrives
   ↓
A B C D are now contiguous
   ↓
TCP can deliver C/D to recv()
```

That's one reason TCP can suffer from **head-of-line blocking**: later data may have arrived at the receiver but can't be delivered to the application until the missing earlier data is available.

With UDP:

```text id="7q2n1p"
A B C D
  ↓
B lost

Application may receive:
A
C
D
```

because UDP doesn't provide TCP's ordered byte-stream guarantee.

### Question 4 — latency

Now imagine a **low-latency market-data feed**.

Why might an application prefer **UDP** over TCP even though TCP gives us reliability and ordering?

Give me **2–3 reasons**, but don't simply say *“UDP is faster.”* Explain what TCP behavior could introduce delay.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #71 | lines 10244-10269 -->
## USER #71

UDP is fast and connectionless and doesn't have overhead like retransmission, relaible, ordered, contention control, receive window.......

## ASSISTANT

Yes — good. Your answer has the right idea. 👍

I'd make it slightly more precise for an interview:

> **“UDP can be attractive for low-latency market data because it is connectionless and doesn't provide TCP's reliability, retransmission, ordering, flow control, or congestion-control mechanisms. This reduces transport-level state and avoids TCP behaviors such as retransmission delays and head-of-line blocking. If packets are lost, the application can detect gaps using sequence numbers and use a separate recovery mechanism.”**

One nuance: **don't say “UDP is fast” as the primary reason.** Say what behavior you're avoiding. UDP can be lower-latency for particular architectures, but it's not universally faster.

Also, you said **“contention control”** — the term you want here is **congestion control**.

### Question 5 — TCP's advantage

Now reverse it.

Suppose we are transferring a **large file** from Client → Server.

Why would TCP generally be more convenient than UDP?

Think about what you would otherwise have to implement yourself if you chose UDP.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #72 | lines 10270-10326 -->
## USER #72

TCP is doing byte tranfer and reliable and ordered......if the content is important we should follow this , we can use udp as well and saparately handle the retransmission but that's another overhead machanism

## ASSISTANT

Exactly. ✅

Your key point is:

> **If every byte matters and we need a reliable, ordered stream, TCP already provides those mechanisms. Reimplementing them over UDP would add application complexity and overhead.**

For a file transfer:

```text id="x0x7yz"
TCP
 ├── ordering
 ├── retransmission
 ├── duplicate handling
 ├── flow control
 └── congestion control
```

With UDP, you'd potentially need to build:

```text id="v3l5c0"
UDP
 ├── sequence numbers
 ├── ACKs
 ├── retransmission
 ├── ordering/reassembly
 ├── duplicate detection
 └── flow/congestion handling
```

So TCP is convenient when **reliable ordered delivery is the primary requirement**.

### Question 6 — one subtle one

Suppose we have:

```text id="2m7xjv"
TCP connection
Client → Server

Message 1 = 1 MB
Message 2 = 10 bytes
```

Part of Message 1 is lost in the network.

The 10-byte Message 2 has already physically reached the server's TCP stack.

**Can the server application receive Message 2 before the missing part of Message 1 arrives? Why or why not?**

This is the classic **TCP head-of-line blocking** question.

<!-- source: raw/2026-09-24_continue_tcp_learning.md | USER #73 | lines 10327-10409 -->
## USER #73

No it cant recieve each send is treated as one big stream which overall should be in sequence which TCP gaurantees

## ASSISTANT

Exactly. ✅

Your wording **“each send is treated as one big stream”** has one tiny adjustment:

> **TCP doesn't treat each `send()` as a message. It treats all sends as one continuous byte stream.**

So:

```text id="p7h9rm"
send(Message 1 = 1 MB)
send(Message 2 = 10 bytes)
             ↓
        TCP byte stream
             ↓
[ Message 1 bytes ][ Message 2 bytes ]
```

If some bytes from Message 1 are missing:

```text id="m0k3hx"
Message 1: ████████ missing ████
Message 2: ██████████          ← already arrived
```

TCP cannot give Message 2 to the application yet because that would violate its **ordered byte-stream guarantee**.

That's **head-of-line blocking**.

### TCP vs UDP now

```text id="0r6d1a"
TCP:
ordered stream
     ↓
missing earlier bytes
     ↓
later bytes wait
     ↓
HOL blocking
```

```text id="4q2v8c"
UDP:
independent datagrams
     ↓
one lost
     ↓
later datagrams can still be delivered
```

This is one of the important reasons a market-data system might prefer UDP: **one lost datagram doesn't inherently block later datagrams at the transport layer.**

---

### Question 7 — multicast

Now let's connect TCP/UDP to the **exchange**.

Imagine an exchange has:

```text id="8x2k1a"
Exchange
   |
   +---- Bank A
   +---- Bank B
   +---- Bank C
   +---- Bank D
   +---- Bank E
   +---- ... 500 receivers
```

The exchange wants to distribute **the same market-data feed** to all 500 receivers.

Why would **UDP multicast** be attractive here compared with creating 500 separate TCP connections and sending the same data 500 times?

Think about **sender workload and network distribution**.

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #43 | lines 4514-4529 -->
## USER #43

oaky next

## ASSISTANT

### Question 25 — TCP vs UDP in the exchange system

In the architecture:

**Exchange → Market Data Gateway → Strategy → Order Gateway → Exchange**

Why would the system typically use **UDP multicast for market data** but **TCP for order messages**?

Explain the reasoning from the perspective of **latency, reliability, and one-to-many vs one-to-one communication**.

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #44 | lines 4530-4562 -->
## USER #44

multicast udp is required for high frequency data and hence used for market data, we use sequence number and recovery mechnaism for missed packets, order, reliablility matters but we will manage at separate application layer once received.....on the other hand order is important , buy, sell, cancel, executed. all must be relaible ordered and on one to one TCP connection

## ASSISTANT

Good answer — **9/10**. Your core reasoning is right.

A few refinements for interview precision:

- **Market data → UDP multicast**
  - One exchange feed needs to reach **many participants simultaneously** → multicast is efficient.
  - Very high message rate → avoid TCP's per-connection/retransmission behavior.
  - UDP itself doesn't guarantee delivery or ordering, so the **application/feed protocol** uses sequence numbers and an exchange-specific recovery mechanism.

- **Orders → TCP**
  - Orders are generally **one client ↔ exchange**.
  - Reliability and ordered delivery are important: new order, cancel, replace, etc.
  - TCP provides reliable, ordered byte-stream delivery.
  - But remember: **TCP reliability does not mean the order was accepted/executed by the exchange**. It only means the bytes were reliably delivered through the TCP connection. Exchange-level acknowledgements/execution messages provide business-level confirmation.

### Strong interview version

> “Market data is naturally one-to-many and extremely high volume, so UDP multicast is commonly used. UDP doesn't provide reliable or ordered delivery, so the feed protocol uses sequence numbers and a recovery mechanism to detect and recover gaps.
>
> Orders are typically one-to-one and are business-critical, so reliable and ordered transport is important. TCP provides that transport-level reliability and ordering. The exchange's application-level acknowledgements then tell us whether the order was actually accepted or executed.”

One subtle distinction worth remembering:

**TCP delivery ≠ order acceptance ≠ order execution.**

That distinction is very interview-worthy.

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #211 | lines 16375-16424 -->
## USER #211

As the market data is at high rate and high volume, I will switch to UDP instead of TCP. Because TCP has lot of in-between steps like rate transmission, order, reliability, head-of-line effect, control flow and condition flow. Such effect which may decrease the efficiency of transferring the data of course. UDP can further improve by using the multicast group address mobile network. So the exchange can send to that address and whoever receives a sign to that multicast group address as a receiver, will receive a provider of network from all of them. This will reduce the number of copies exchanging the user. The data to work to different hosts or to different data as a subject. Now, after receiving the data, as generally the data is needed in incremental way, I will maintain an order book. So data will be coming from the receiver to the consumer and who basically have to take the order book. So data should use the SPSC mechanism which is quite fast enough and proven. In a sign of consumer producer relationship which uses internally atomic and we have to release an order. So the other way to use the border point is to separate the tail and head in the cache line. So get the cache bonds and the folds effectively not occur. What do you need to do is it? Other than that, when the decision will be taken on order, I will transfer to the exchange via gateway. And that connection should be DCB because we don't basically allow to order something. Not allowed but we cannot manage like if something is lost or the OTP connection. We need the reliability in case of order so that the knowledge will be received. Then the application will market as order placed. Okay.

## ASSISTANT

Yes. Your architecture is fundamentally correct. Speech-to-text mangled a few words, but I understood what you meant.

For this interview, I'd call that a **good answer**, with a few precision improvements.

Your overall architecture is:

```text
                    Exchange
                       │
              UDP multicast market data
                       ↓
                  Feed Receiver
                       ↓
              sequence/gap handling
                       ↓
                  SPSC queue
                       ↓
                 Order Book
                       ↓
              Trading Algorithm
                       ↓
                 Order Gateway
                       │
                      TCP
                       ↓
                    Exchange
```

Your **UDP multicast reasoning is correct**: high-rate one-to-many distribution, low protocol overhead, and the network replicates multicast traffic rather than the exchange maintaining a separate market-data stream per receiver. But I'd avoid saying UDP is chosen simply because TCP is “less efficient.” The stronger point is that TCP's reliable ordered byte stream can introduce retransmission/head-of-line effects, whereas market-data systems often prefer timely delivery and handle sequence gaps/recovery at the application level.

Your **SPSC answer is strong**, assuming the architecture actually has one producer and one consumer. You correctly brought up `head`/`tail`, atomics, acquire/release and separating frequently modified indices onto different cache lines to reduce false sharing. Don't volunteer all those implementation details unless they ask—otherwise you give them five new directions to drill you. 😄

Your **order gateway over TCP** reasoning is also correct: orders, cancels, acknowledgements and execution reports require reliable handling. One important nuance for a trading interview: TCP reliability doesn't eliminate the need for **application-level order IDs, state management and reconciliation**. A connection can disappear at awkward times, such as after the exchange received an order but before you received its acknowledgement.

That's enough. **System architecture: covered. ✅**

### Question 5 — C++ performance

Yohei asks:

> “Someone tells you that replacing every mutex in our trading application with atomics will make it faster. Do you agree? Why or why not?”

Keep this one to about **60–90 seconds**, as you would in the real interview.

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #25 | lines 3801-3884 -->
## USER #25

Sento is basically have the boundary message system where it is using UDP protocol, and either the message or the datagram will be sent completely or lost completely. Receive will always receive the packet and not receive the lost packet. And the retransmission, sequence number, all such mechanism should be handled in the application layer.

## ASSISTANT

Yes — **your core understanding is correct.** ✅

Just one terminology point: `sendto()` itself doesn't create the message boundary; **UDP provides the datagram/message boundary**. `sendto()` sends one UDP datagram.

For example:

```cpp
sendto(fd, buffer, 100, ...);
```

Conceptually:

```text
Application
   |
   | one UDP datagram = 100 bytes
   ↓
Network
```

The receiver gets that datagram as a unit:

```text
recvfrom()
   ↓
100 bytes
```

or, if the datagram was lost:

```text
recvfrom()
   ↓
nothing for that datagram
```

Unlike TCP, you don't normally get:

```text
50 bytes now
50 bytes later
```

for one UDP datagram.

### And yes, reliability is application-level

UDP itself doesn't provide:

- ❌ retransmission
- ❌ ordering
- ❌ duplicate detection
- ❌ application-level sequence numbers
- ❌ recovery

So a market-data feed might do:

```text
UDP multicast
     ↓
101
102
103
105  ← gap detected
     ↓
Application detects missing 104
     ↓
Recovery mechanism
```

That's exactly why **sequence numbers + gap detection + recovery** are important for market-data systems.

One small nuance: UDP does have a checksum for detecting certain transmission corruption, but that's different from reliability/retransmission.

So I'd mark **`sendto()` / `recvfrom()` = understood. ✅**

Next: **`close()`**, then we'll do the **4-tuple and multiple-client model** to finish sockets.

