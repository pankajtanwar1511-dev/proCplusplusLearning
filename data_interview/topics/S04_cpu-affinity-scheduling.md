# S04 cpu-affinity-scheduling

Grouped verbatim from 5 exchanges in 3 source chat(s):

- raw/2026-09-25_continue_day_5_interview_practice.md (2)
- raw/2026-09-25_multicast_learning_continuation.md (2)
- raw/2026-09-26_review_interview_preparation_plan.md (1)

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #198 | lines 15285-15393 -->
## USER #198

this could happen by scheduling or preemption behaviour by OS -> To save this I will set affinity to core and isolate the core. SO the full cpu time on that core will be given to that thread

## ASSISTANT

Good. That's one strong hypothesis, but I'd push you on one sentence:

> "The full CPU time on that core will be given to that thread."

**Affinity alone does not guarantee that.**

CPU affinity means:

> Keep this thread on a specified CPU/set of CPUs.

It reduces **CPU migration**, which helps preserve cache/TLB locality. But other threads, kernel work and interrupts may still execute on that CPU.

**Core isolation** goes further: we try to keep ordinary scheduler work away from that CPU. For a latency-critical setup, you might additionally consider IRQ affinity, scheduler policy/priority, housekeeping placement, etc.

So conceptually:

```text
CPU affinity
    ↓
reduce thread migration

Core isolation
    ↓
reduce competing scheduled tasks

IRQ placement / OS tuning
    ↓
reduce interruptions

Result
    ↓
more deterministic execution
    ↓
better tail latency
```

But there's an even more important interview point: **don't immediately change production configuration just because scheduling is a plausible explanation.**

First establish **why the thread wasn't running**.

For example, I'd want to distinguish:

```text
Runnable but not scheduled
        vs
Sleeping / blocked
```

Those imply completely different problems.

If it's **runnable but not scheduled**, I'd investigate scheduler/preemption, competing tasks on that CPU, migrations, interrupts and CPU affinity/isolation.

If it's **sleeping**, maybe it's waiting on:

```text
mutex / futex
condition variable
I/O
page fault
etc.
```

That's why tracing the thread state during those 8 ms gaps matters.

---

### Interviewer follow-up

I now give you more evidence:

> We inspect the thread.
>
> During the latency spike, the algo thread is **not runnable**. It is sleeping inside a `futex` wait.
>
> Looking at the code, you find this:

```cpp
std::mutex m;

void onMarketData(const MarketData& md)
{
    std::lock_guard<std::mutex> lock(m);

    updateOrderBook(md);
    calculateSignal(md);
}
```

Another thread occasionally does:

```cpp
void generateReport()
{
    std::lock_guard<std::mutex> lock(m);

    createLargeReport();   // sometimes takes 5-8 ms
}
```

Now tell Henry and Yohei:

**What exactly is happening, why does it primarily damage p99/p99.9 rather than p50, and how would you redesign this?**

<!-- source: raw/2026-09-25_continue_day_5_interview_practice.md | USER #218 | lines 16630-16657 -->
## USER #218

No, it is not correct. The code can schedule the other thread on it and the pinned thread can go to C which I will call the context switching. Though it may not may, it will come on the same code as it is already claimed to that code but context switching can happen. Other threads may also come on that code. Other than that, Cache, Mises may also occur if the other thread occupying the other threads. Cache, Mises may also occur if the other thread occupies the Cache and Cache, which was related to our thread. Then Cache misses me, and we may need to face two Cache. Everyone from Aalphu, Aalphu, Aalphu, Maha.

## ASSISTANT

Correct. ✅ I understood despite speech-to-text.

Affinity means the latency-sensitive thread is restricted to CPU 4; it **doesn't reserve CPU 4 exclusively**. Other schedulable work can still run there, causing preemption/context switches. Interrupts/kernel activity can also interfere unless separately managed.

And yes, cache misses remain possible even without migration: the working set may exceed cache capacity, conflicting data can evict lines, shared caches can be disturbed by other cores, and normal data access can simply miss.

So:

```text
CPU affinity ≠ CPU isolation ≠ zero cache misses
```

**CPU affinity/performance: covered. ✅**

### Question 12 — C++ move semantics

Henry:

> “Why should a move constructor often be marked `noexcept`, particularly for a type stored inside `std::vector`?”

This one is very interview-relevant. Short answer.

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #82 | lines 7769-7841 -->
## USER #82

cpu affinity is simply says do not schedule any thread on this core and we simple pin one thread on that core so that it will get all the time as well as minimize the kernel interaction by preallocating the space, load the pages in page table before hot path. cache warming, context switch will be safe here.. lock contention redured like using SPSC if required etc...

## ASSISTANT

Good answer. **The core idea is correct**, especially the latency/jitter angle. 👍

A few refinements:

### CPU affinity

CPU affinity means:

> **Restrict a thread/process so the scheduler can run it only on specified CPU core(s).**

It does **not inherently mean “the core cannot run any other thread.”**

For example:

```text
Core 0 → OS / other work
Core 1 → Feed handler  ← pinned here
Core 2 → Strategy
Core 3 → Other work
```

You *can* deliberately isolate a core so very little else runs there, but that's a separate system-level optimization.

### Why pin the feed handler?

Your points are good:

- **Less CPU migration**
  - Thread doesn't bounce between cores.
  - Better cache locality.
- **More predictable latency**
  - Reduces some scheduling/migration-related jitter.
- **Cache locality**
  - Hot data/code can remain in that core's caches.
- Combined with other techniques:
  - avoid allocations in hot path
  - avoid page faults
  - pre-touch memory where appropriate
  - reduce locks
  - use SPSC queues where architecture allows

One wording correction:

> “context switch will be safe here”

I'd say:

> **CPU affinity can reduce CPU migration, but it doesn't eliminate context switches.**

If another higher-priority task/interrupt runs on that CPU, the feed handler can still be descheduled.

---

### Next question — Allocation avoidance

You're processing market-data packets on the **hot path**.

Why might repeatedly doing something like:

```cpp
auto msg = std::make_unique<Message>();
```

for every incoming market-data packet be undesirable in a low-latency system?

And what alternatives could you use?

<!-- source: raw/2026-09-25_multicast_learning_continuation.md | USER #83 | lines 7842-7947 -->
## USER #83

how it reduce cpu migration if other thread can get that core context sitch, scheduling and cache removal, tlb removal etc.. is still performed

## ASSISTANT

Yes — **exactly**, and this is an important distinction.

CPU affinity does **not** guarantee:

> “Nothing else runs on this CPU.”

It guarantees:

> “This thread is restricted to these CPU(s).”

So if the feed handler is pinned to Core 2:

```text
Core 2
  |
  +-- Feed handler
  +-- OS/kernel work
  +-- interrupts
  +-- other threads allowed on Core 2
```

The feed handler can still be **context-switched out**.

### Then how does affinity reduce migration?

Without affinity:

```text
Feed handler
   Core 1
     ↓
   Core 3
     ↓
   Core 0
     ↓
   Core 2
```

The thread can migrate between CPUs.

Each migration can hurt locality because the thread may encounter different CPU caches and NUMA locality.

With affinity:

```text
Feed handler
      ↓
    Core 2
      ↓
    Core 2
      ↓
    Core 2
```

It **cannot migrate to Core 1/3/0**, even though another task can temporarily run on Core 2.

So affinity reduces **CPU migration**, not **context switching**.

### And you're right about cache/TLB

A context switch can cause performance disruption, but don't say:

> “Every context switch removes the cache and TLB.”

That's too strong.

Modern CPUs generally **do not simply flush the entire cache on every context switch**. Cache contents can remain useful, although another workload may evict them.

TLB behavior depends on the CPU/OS and address-space switch; modern CPUs have mechanisms such as **ASIDs/PCIDs** to reduce the need for full TLB flushing.

### For very low latency

That's why you often combine:

```text
CPU affinity
     +
CPU/core isolation
     +
interrupt affinity
     +
minimal competing work
     +
lock-free/SPSC where appropriate
     +
allocation avoidance
     +
pre-faulted memory
```

The goal isn't merely **“pin the thread.”**

The goal is:

> **Make the execution environment more predictable and reduce sources of latency jitter.**

That distinction is exactly the kind of thing a quant interviewer may probe.

Now we can return to the **allocation-avoidance** question I asked.

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #106 | lines 16281-16518 -->
## USER #106

scheduler will basically give each thread fair time if the priority is not mentioned by fair scheduler like the least given time thread will be loaded after some time. It can not execute more than 8 threads at a time if cores are 8 only for example. but to run all so the user think everything running parallel the scheduler wrks behind the scene but parallelism only to 8 threads here.......

so scheduler will take the current thread and send it to sleep and load other less time given thread will be loaded, so context switching will comes into the picture,,,this will basically keep the registers, stack pointers etc when do switching....also the new thread ma earlier lied in different core will not be loaded in this core so the cache will not be warm potentially and a larger bad effect to load the cache, tbl missed, page fault will comes into the picture......And this happens continuously on thread switching which is quite frequent.

To save these issues n switching we can pin the thread to core so that it always stay on the same core, it doesn't mean the context switching will not happen but whenever happen it will run in that core and other thread can also run on that core...
Now we can also isolate the core as well so that we can say ohhh we pinned this thread to you and isolates you please work for this thread -> hence no switching on this core and everthing stay active and warmm....and best use for hot path in Finance for strategy order etc....

## ASSISTANT

Yes — this is a strong answer. Your overall model is correct, including the important distinction between **affinity** and **isolation**.

### Day 8 — Q14 Score: **9/10 🟢**

A few precision corrections will make it interview-ready.

### 1. Concurrency vs parallelism — correct

With 8 logical CPUs, roughly:

```text
100 runnable threads

Concurrency:
all 100 can make progress over time

Parallelism:
at most ~8 execution contexts simultaneously
```

assuming we're talking about 8 logical CPUs available to the process.

The scheduler time-shares runnable threads.

One terminology point: Linux's normal scheduler is fair-oriented, but don't explain it simply as:

> "the thread which got least time always runs next."

That's an oversimplification. Just say the scheduler tries to distribute CPU time among runnable tasks according to scheduling policy, priorities/weights, affinity, etc.

---

### 2. Context switching — correct

Suppose:

```text
Core 2

Thread A running
     ↓
scheduler switches
     ↓
save A's architectural execution state
     ↓
restore B's state
     ↓
Thread B runs
```

Registers, instruction/stack state and scheduler bookkeeping are involved.

Your performance observation is also good:

```text
Thread A
  ↓
cache/TLB working set useful

context switch

Thread B
  ↓
different working set
  ↓
cache/TLB pressure
```

Then A returns and may have to rebuild some locality.

One correction:

> Context switch does **not inherently cause a page fault**.

It can increase cache/TLB misses and disturb locality. A later memory access could fault for independent reasons, but page fault isn't a necessary consequence of context switching.

---

## 3. CPU affinity — exactly the distinction I wanted

You correctly said:

> Pinning a thread to a core doesn't mean other threads cannot run there.

Exactly.

```text
Thread A affinity → CPU 3

means:

A should execute on CPU 3
and won't normally migrate to CPU 7, 2, etc.

It does NOT mean:

CPU 3 belongs exclusively to A
```

Therefore:

```text
CPU 3:

AAAAAA
      BBB
         AAAAA
              kernel work
                         AAAA
```

can still happen.

Affinity primarily helps prevent **migration** and can improve locality/predictability.

---

## 4. Isolation goes further

This part of your answer was also good.

For a latency-sensitive core, system configuration can try to keep unrelated work away:

```text
Normal CPU

strategy
logger
background worker
kernel activity
other process
...


Dedicated/isolated CPU

strategy thread
strategy thread
strategy thread
...
```

Combined with:

```text
CPU affinity
     +
core isolation
     +
NUMA-aware memory
     +
pre-touching
     +
allocation avoidance
     +
careful interrupt/IRQ placement
```

you can significantly reduce sources of latency jitter.

### One correction to your wording

Don't promise:

> "isolation means no switching on this core."

That's too absolute.

Even an isolated CPU isn't magically outside the OS. Interrupts, kernel activity, scheduling configuration, IRQ affinity and other details still matter.

Better interview wording:

> **CPU affinity prevents my hot thread from migrating across CPUs. Core isolation reduces unrelated scheduler activity on the selected CPU. Together they improve cache locality and reduce scheduling/context-switch jitter, but isolation doesn't mean the CPU can never execute kernel or interrupt work.**

That's a very strong low-latency answer.

**Q14 cleared 🟢.**

---

## Day 8 — Q15: C++20 synchronization primitives

We'll keep this quick. You already know mutex/CV/atomics well.

Match these four tools to what problem they solve:

```cpp
std::atomic_ref
std::counting_semaphore
std::latch
std::barrier
```

Imagine these situations:

**A.** I have 8 worker threads. Main should wait until **all 8 finish startup**, once. After that, synchronization object isn't needed.

**B.** I have 8 threads doing repeated simulation phases:

```text
phase 1
   ↓
everyone meet
   ↓
phase 2
   ↓
everyone meet
   ↓
phase 3
```

**C.** A resource pool has exactly **4 available resources**. Up to 4 threads may enter concurrently; thread #5 must wait until someone releases one.

**D.** I already have:

```cpp
int counter;
```

and under suitable lifetime/alignment/concurrency conditions I want to perform atomic operations through a reference-like wrapper rather than changing its declared type to:

```cpp
std::atomic<int>
```

Which tool matches **A/B/C/D**, and explain the basic reason?

