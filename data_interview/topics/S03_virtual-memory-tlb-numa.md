# S03 virtual-memory-tlb-numa

Grouped verbatim from 7 exchanges in 1 source chat(s):

- raw/2026-09-26_review_interview_preparation_plan.md (7)

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #98 | lines 14876-15025 -->
## USER #98

Okay next

## ASSISTANT

## Day 8 — Q12: Virtual Memory → Page Fault → TLB

Let's build this from one scenario.

Suppose our low-latency application does:

```cpp
constexpr std::size_t SIZE = 4ULL * 1024 * 1024 * 1024; // 4 GB

char* buffer = new char[SIZE];
```

Assume allocation succeeds.

### Q12.1 — Virtual vs physical memory

Immediately after `new` returns, suppose:

```cpp
buffer == 0x7F0000000000
```

Do you think the OS necessarily has already taken **4 GB of physical RAM**, populated every page, and made all of it resident just because `new` succeeded?

Or could we have something conceptually like:

```text
Process virtual address space

0x7F0000000000
      │
      ├── page 0 ──→ ?
      ├── page 1 ──→ ?
      ├── page 2 ──→ ?
      ├── page 3 ──→ ?
      ...
      └── ~4 GB virtual range
```

with physical backing/population happening as pages are actually touched?

Explain what you think happens.

---

### Q12.2 — First touch / page fault

Now I start:

```cpp
buffer[0]       = 1;
buffer[4096]    = 2;
buffer[8192]    = 3;
```

Assume 4 KiB pages for this example.

Why could the **first access** to each new page be much more expensive than later accesses?

What do you understand by a **page fault** here?

---

### Q12.3 — TLB

Once pages are mapped, CPU repeatedly needs translations:

```text
virtual address
      ↓
page-table translation
      ↓
physical address
```

Walking page tables repeatedly would itself be expensive.

What do you think the CPU uses as a cache for recent:

```text
virtual page → physical page
```

translations?

That's the **TLB — Translation Lookaside Buffer**.

Explain what you think happens for:

```text
TLB hit
vs
TLB miss
```

And one trap:

> Does **TLB miss = page fault**?

---

### Q12.4 — Connect it to low latency

Finally, suppose our market-data application does:

```cpp
auto buffer = allocate_large_buffer();
```

during startup and then immediately starts receiving packets.

Compare that with:

```cpp
auto buffer = allocate_large_buffer();

// touch the pages during initialization
for (std::size_t i = 0; i < SIZE; i += page_size)
    buffer[i] = 0;

// NOW enter latency-sensitive processing
start_market_data();
```

Why could the second design give us more predictable **p99/p99.9 latency**?

Take all four together. I mainly care about your chain:

```text
virtual memory
    ↓
physical backing / page mapping
    ↓
first touch
    ↓
page fault
    ↓
page table
    ↓
TLB
    ↓
hot-path latency
```

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #99 | lines 15026-15413 -->
## USER #99

When heap allocate by kernel suing mmap and brk. the page table will be mappen irtual address to physical address but initialially the phisycal addresses is not available in ram and present bit marked as 0. So whenever our code try to load any memory to access in cache it will check the physical address needed via virtual address. for that via MMU tlb -> cr3 -> pagetable -> virtual address -> physical address -> present bit (true than loaded) false then request page fault by providing the reason and virtual address etc in cr2 or some register i am not sure now. then kernel comes into the picture see present bit is 0, load the page in the ram from disk...and this happen for every page which is generally of 32kb.
in low latency we generally in a for loop access the first bit of each page so that it will be loaded in the ram before entering in the hot path and also lock the pages if required if you don't want them to swap in future during program exists.

when we successfully find the virtual to physical address it stored in tlb cache for fast look up next time to avoid walking in the page table again as it may be expensive(why?)

if tbl hit then okay load the cache from ram if present bit is 1.

If tlb miss then walkthrough the whole process 

Check my understanding

## ASSISTANT

Your overall chain is good, but there are **three important corrections**: demand paging does not usually mean “load from disk,” page size is typically 4 KiB rather than 32 KiB on common x86-64 setups, and allocation doesn't necessarily establish all physical mappings immediately.

### Day 8 — Q12 Score: **8/10 🟢**

Let's correct your model from beginning to end.

## 1. Allocation

You said:

> page table will map virtual address to physical address, but physical address is not available in RAM.

Close, but don't assume every page already has a final physical mapping.

For a large anonymous allocation, conceptually:

```text
new/malloc
   ↓
allocator / OS virtual-memory mechanism
   ↓
reserve/map virtual address range
   ↓
many pages may not yet have private physical frames
```

So:

```cpp
char* p = new char[4_GB];
```

doesn't necessarily mean:

```text
4 GB virtual
    +
4 GB physical RAM immediately committed/populated
```

This is why **virtual memory allocation and resident physical memory are different concepts**.

Also, as we discussed earlier, don't state that every `new` directly calls `brk`/`mmap`; the allocator may satisfy it from memory it already manages.

---

## 2. First access → page fault

Suppose 4 KiB pages:

```cpp
p[0]    = 1;
p[4096] = 1;
p[8192] = 1;
```

On first touch, the CPU attempts address translation.

Conceptually:

```text
virtual address
      ↓
TLB lookup
      ↓ miss
page-table walk
      ↓
mapping not currently usable/present for this access
      ↓
page fault
      ↓
kernel page-fault handler
      ↓
establish appropriate physical backing/mapping
      ↓
update page-table entry
      ↓
retry instruction
```

Your understanding of the **CPU → fault → kernel → establish mapping → retry** flow is good.

On x86, **CR2 holding the faulting virtual address** is indeed the detail you were remembering. You don't need that level for the interview unless someone asks about x86 specifically.

---

## 3. Important: page fault does NOT mean disk

You said:

> kernel loads the page into RAM from disk.

Sometimes — but **not generally**.

There are different reasons for page faults.

For newly touched anonymous memory:

```text
new anonymous page
      ↓
first write
      ↓
page fault
      ↓
kernel provides/maps a physical page
```

There may be **nothing to read from disk**.

Contrast that with a page that was previously swapped out:

```text
page was resident
      ↓
swapped to disk
      ↓
access it again
      ↓
page fault
      ↓
disk/storage I/O may be required
```

Or a memory-mapped file:

```text
mmap(file)
   ↓
access page not resident
   ↓
page fault
   ↓
file contents may need to be fetched
```

So distinguish:

```text
Minor page fault
→ mapping/backing can be resolved without storage I/O

Major page fault
→ requires storage I/O
→ MUCH more expensive
```

That's particularly important for low latency.

---

## 4. Page size correction

You said generally **32 KB**.

Don't memorize that.

On typical x86-64 Linux systems, the common base page size is:

> **4 KiB**

although page sizes are architecture/platform dependent and larger pages such as **2 MiB huge pages** are also relevant.

So our loop example:

```cpp
for (std::size_t i = 0; i < size; i += 4096)
    p[i] = 0;
```

touches each 4 KiB page **assuming that is the system's page size**.

In real code, don't hardcode it without knowing the platform.

---

# 5. Your TLB understanding is correct

You said:

> virtual→physical translation is stored in TLB so next time we avoid page-table walking.

Exactly.

Think:

```text
CPU generates virtual address
             ↓
          TLB lookup
          /        \
       HIT          MISS
        ↓             ↓
translation      page-table walk
available             ↓
        ↓        obtain translation
physical address      ↓
                 populate TLB
```

### Why is page-table walking expensive?

Because the page table itself is a multi-level data structure stored in memory.

On x86-64, conceptually:

```text
Virtual address
      ↓
top-level table
      ↓
next-level table
      ↓
next-level table
      ↓
next-level table
      ↓
page-table entry
      ↓
physical page
```

So without the TLB, translation could require **multiple dependent memory accesses** before the CPU even gets the translation needed for the actual data access.

Hardware page-walk caches and CPU caches help, so don't interpret that as “always several DRAM accesses.” But it's still much more expensive than a TLB hit.

That's why the TLB is so important.

---

# 6. TLB miss ≠ page fault

This distinction is extremely interviewable.

### TLB miss but valid page table

```text
TLB
 ↓
MISS
 ↓
page-table walk
 ↓
PTE says:
"Yep, mapping exists"
 ↓
put translation into TLB
 ↓
continue
```

**No page fault required.**

### TLB miss + translation requires OS handling

```text
TLB
 ↓
MISS
 ↓
page-table walk
 ↓
cannot complete normally
 ↓
PAGE FAULT
 ↓
kernel
```

Therefore:

> **TLB miss means translation wasn't cached in the TLB. Page fault means the CPU cannot complete the memory access using the current translation/protection state and transfers control to the OS fault handler.**

---

# 7. Your low-latency conclusion is very good

This:

```cpp
allocate_big_buffer();

for (each page)
    touch(page);

enter_hot_path();
```

moves first-touch page-fault work away from:

```text
MARKET DATA HOT PATH
```

into:

```text
INITIALIZATION
```

That's exactly the idea.

And you correctly mentioned locking resident pages. On systems such as Linux, mechanisms such as memory locking can be used where appropriate to reduce the risk of important pages being paged out.

The objective is:

```text
startup
  ↓
allocate
  ↓
pre-touch
  ↓
establish physical backing/mappings
  ↓
possibly lock critical memory
  ↓
warm relevant structures
  ↓
HOT PATH
```

instead of:

```text
HOT PATH
   ↓
random first touch
   ↓
page fault 💥
   ↓
kernel work
   ↓
latency spike
   ↓
bad p99/p99.9
```

### One subtle point

Pre-touching does **not mean your TLB will permanently contain all translations**. TLB capacity is limited.

For a gigantic 4 GB working set, translations will naturally be evicted.

Pre-touch primarily helps you avoid unexpected **first-touch physical-page establishment/page faults** in the critical path. Huge pages can separately help with **TLB reach**, which leads directly into our next topic.

So your corrected chain is:

```text
virtual allocation
       ↓
physical pages may not all be populated yet
       ↓
first touch
       ↓
possible page fault
       ↓
kernel establishes mapping/backing
       ↓
page tables contain translation
       ↓
TLB caches translations
       ↓
TLB hit = fast
TLB miss = page-table walk
       ↓
TLB miss ≠ necessarily page fault
```

**Q12 cleared. 🟢**

And conveniently, **Q13 is huge pages + NUMA**, which builds directly on why a limited-size TLB becomes interesting for a large working set.

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #100 | lines 15414-15670 -->
## USER #100

wait i thing just you said pagetable on heap allocation may not mao all virtual to physical address...... think my mental model is mapping of all the virtual->physical will be there but physical memory not loaded in ram is possible.......I understand in my memory model that if we don't have that mappint in the age table then on access it crash by kernel

## ASSISTANT

Yes — **this is the exact point in your mental model that needs correction.** You're currently thinking:

> “Every virtual page must already have a valid virtual→physical mapping in the page table. Otherwise accessing it would crash.”

That is **not required**. A missing/not-present mapping can be completely normal and is one of the main purposes of page faults and demand paging.

Consider:

```cpp
char* p = new char[1_GB];
```

Conceptually, the OS may establish that this **virtual address range is valid for your process**:

```text
Process virtual address space

0x100000 ┌─────────────────┐
         │                 │
         │   Valid 1 GB    │
         │ virtual region  │
         │                 │
         └─────────────────┘
```

But that does **not** require every page to already have a present PTE mapping it to its own physical RAM frame.

For a page that hasn't been populated yet, conceptually you can have:

```text
Virtual page X
      ↓
page-table walk
      ↓
not-present / no usable present mapping
      ↓
PAGE FAULT
```

And here's the crucial part:

> **Page fault does NOT automatically mean crash.**

A page fault is initially just a CPU exception/trap to the kernel:

```text
CPU cannot complete memory access
            ↓
        page fault
            ↓
     kernel examines WHY
          /       \
   legitimate      illegal
      ↓               ↓
 resolve it        process fault
      ↓            e.g. SIGSEGV
retry instruction
```

### Example: legitimate demand paging

Your process owns the virtual region, but this particular anonymous page hasn't been populated yet.

```text
p[4096] = 10
    ↓
TLB miss
    ↓
page-table walk
    ↓
no present usable mapping
    ↓
#PF
    ↓
kernel asks:
"Is this virtual address inside a valid mapping
 belonging to this process?"
    ↓
YES
    ↓
provide/map physical backing
    ↓
update PTE
    ↓
retry p[4096] = 10
    ↓
SUCCESS
```

Your application may not notice anything except the additional latency.

---

### Now compare an actually illegal address

Suppose:

```cpp
int* p = reinterpret_cast<int*>(0x123);
*p = 10;
```

Again:

```text
access
  ↓
cannot translate/permit access
  ↓
page fault
  ↓
kernel checks process's virtual-memory mappings
  ↓
"Does this process own a valid region covering 0x123?"
  ↓
NO
  ↓
cannot resolve fault
  ↓
SIGSEGV
  ↓
normally process terminates
```

So **both scenarios can initially cause a CPU page fault**.

The difference is whether the OS can legitimately resolve it.

---

## The missing piece in your model: VMA vs page table

On Linux, it's useful to distinguish the process's **virtual memory areas (VMAs)** from individual populated page-table mappings.

Very simplified:

```text
Process memory-management metadata / VMAs

"This process legitimately owns:
0x10000000 ───────── 0x50000000
read/write anonymous memory"

                 ↓

Individual page-table entries

Virtual page 0 → physical frame 781       present
Virtual page 1 → not populated yet
Virtual page 2 → not populated yet
Virtual page 3 → physical frame 923       present
...
```

So when page 1 faults, the kernel doesn't simply say:

> “PTE isn't present → kill process.”

It can check:

> “Is this address part of a valid VMA, and is this access permitted?”

If yes, it may satisfy the fault.

This separation is the piece you were missing.

---

## Also correct another part of your earlier model

You were thinking:

> “Physical memory exists but isn't loaded into RAM.”

For **fresh anonymous memory**, that's not the best model.

A physical page/frame is RAM.

For a newly demand-paged anonymous page, think:

```text
Before first touch:

valid virtual region
      ↓
no private physical RAM frame necessarily assigned yet


First touch:
      ↓
page fault
      ↓
kernel establishes physical backing/mapping
      ↓
PTE becomes usable/present
      ↓
physical RAM page
```

That's different from a **swapped-out page**:

```text
Virtual page
    ↓
its content exists in swap/storage
    ↓
not currently resident in RAM
    ↓
access
    ↓
major page fault
    ↓
bring contents back into physical RAM
```

Your previous “load it from disk into RAM” model applies much better to **swapped/file-backed nonresident data**, not every first touch of fresh anonymous memory.

---

### Lock this mental model

```text
Virtual address is valid for process
             ≠
PTE currently maps it to resident physical page
             ≠
address is invalid
```

And:

```text
PAGE FAULT
    │
    ├── valid address + resolvable condition
    │        ↓
    │     kernel fixes it
    │        ↓
    │     continue
    │
    └── invalid/prohibited access
             ↓
          cannot fix
             ↓
          SIGSEGV etc.
```

This is actually an important correction for your low-latency mental model. **A page fault is not synonymous with a crash; it is the mechanism that enables demand paging.**

Once this clicks, TLB, pre-touching, `mlock`, huge pages, and NUMA all fit much more naturally.

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #101 | lines 15671-15731 -->
## USER #101

okay page table entry will be there on heap or any allocation, but not necessary it maps with the physical address right?

## ASSISTANT

Yes, **conceptually that's much closer**, with one small precision:

> The virtual region can be valid for your process, while a particular virtual page does **not yet have a present mapping to a physical frame**.

I wouldn't insist that a fully populated leaf **page-table entry must already physically exist for every page** immediately after allocation. Page-table structures themselves can also be created lazily.

The important mental model is:

```text
After large allocation:

Virtual address range
        ↓
Valid for this process (VMA)
        ↓
Individual virtual page
        ↓
May NOT yet have a present mapping
to a physical RAM frame
```

Then first touch:

```text
p[some_page] = 10
       ↓
TLB miss
       ↓
page-table walk
       ↓
no usable/present physical mapping
       ↓
PAGE FAULT
       ↓
kernel checks VMA
       ↓
"Valid address + valid write?"
       ↓ YES
establish physical backing
       ↓
update/create required page-table mapping
       ↓
retry instruction
       ↓
success
```

So don't memorize **“PTE will always already be there.”**

Memorize:

> **The virtual address range can already belong to my process even though the physical-page mapping for an individual page hasn't been established yet. First access can fault and cause the kernel to establish it.**

That's the accurate model. ✅

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #102 | lines 15732-15980 -->
## USER #102

can you make a simple how a page table look like we have separate entries of stack, heap etc.....don't make image please

## ASSISTANT

Yes. And the first important point is:

> **The page table does not normally have entries labeled “stack”, “heap”, “data”, etc.**

Those are **virtual-memory regions**. The page table ultimately works with **virtual pages → physical frames**.

Let's use a tiny imaginary process.

```text
Process Virtual Address Space

High address
0xFFFF
┌──────────────────────────────┐
│ Stack                        │
│                              │
├──────────────────────────────┤
│                              │
│ mmap / shared libraries      │
│                              │
├──────────────────────────────┤
│ Heap                         │
│                              │
├──────────────────────────────┤
│ .bss / .data                 │
├──────────────────────────────┤
│ .text                        │
└──────────────────────────────┘
0x0000
Low address
```

Assume, just for demonstration, every page is **4 KB**.

The OS has metadata describing these regions. On Linux, think of VMAs conceptually like:

```text
Virtual Memory Areas (simplified)

Virtual range             Meaning        Permissions
-----------------------------------------------------
0x1000 - 0x4FFF           .text          R-X
0x5000 - 0x6FFF           .data/.bss     RW-
0x7000 - 0xAFFF           heap           RW-
...
0xE000 - 0xFFFF           stack          RW-
```

This tells the kernel:

> `0x8000` is a legitimate address belonging to the process's heap region.

But this is **not yet the page table**.

---

## Now the page table

Let's imagine these virtual pages:

```text
Virtual page     Region       Physical frame       Present
-----------------------------------------------------------
0x1000           text         frame #100           1
0x2000           text         frame #101           1
0x3000           text         frame #102           1

0x5000           data         frame #210           1
0x6000           data         frame #211           1

0x7000           heap         frame #350           1
0x8000           heap         ---                  0
0x9000           heap         ---                  0
0xA000           heap         frame #420           1

...

0xE000           stack        frame #800           1
0xF000           stack        frame #801           1
```

Notice something important:

```text
0x8000
   ↓
belongs to valid HEAP VMA
   ↓
but currently no present physical mapping
```

Now your program accesses:

```cpp
p[...];   // resolves somewhere inside virtual page 0x8000
```

CPU:

```text
Virtual address 0x8ABC
        ↓
virtual page = 0x8000
offset       = 0xABC
        ↓
TLB lookup
        ↓
MISS
        ↓
page-table walk
        ↓
no present mapping
        ↓
PAGE FAULT
```

Kernel receives the fault and checks its virtual-memory metadata:

```text
Kernel:
"0x8ABC... does this belong to a valid VMA?"

             ↓

0x7000 - 0xAFFF = heap, RW

             ↓
            YES
```

So it can establish backing:

```text
Before:

Virtual page     Physical frame    Present
0x8000           ---               0


After fault handling:

Virtual page     Physical frame    Present
0x8000           frame #351        1
```

Then the CPU retries the instruction.

---

## Compare with an invalid address

Suppose:

```cpp
int* p = reinterpret_cast<int*>(0xC123);
*p = 10;
```

And there is **no VMA covering `0xC123`**.

```text
access 0xC123
     ↓
cannot complete translation/access
     ↓
page fault
     ↓
kernel checks VMAs
     ↓
0xC123 belongs to process?
     ↓
    NO
     ↓
cannot resolve
     ↓
SIGSEGV
```

That's the distinction we were discussing.

---

## One more important thing

The real x86-64 page table doesn't look like my flat table:

```text
virtual page → physical frame
```

It's **multi-level**, roughly conceptually:

```text
Virtual Address
      ↓
top-level page table
      ↓
next level
      ↓
next level
      ↓
next level
      ↓
Page Table Entry (PTE)
      ↓
Physical frame
```

We represent it as a flat table only because it's much easier to understand.

So keep **three separate structures/concepts** in your head:

```text
1. Process virtual address layout

   text | data | heap | mmap | stack


2. VMA / OS metadata

   "0x7000-0xAFFF is valid RW heap memory"


3. Page tables

   virtual pages
        ↓
   physical frames
        ↓
   permissions/present/etc.
```

And then:

```text
TLB
 ↓
small fast CPU cache of recent
virtual-page → physical-frame translations
```

That's the clean mental model I want you to carry into the next question.

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #104 | lines 16035-16155 -->
## USER #104

4kb -> 500000
2mb -> 1000

tlb has to store less entries and can hit frequently if we actively working on these pages.
on the other hand as tlb is limited old one swap with the recent used page and more importantly do additional work to traverse to page table.

huge pages can improve performace as they can marked as a big page all loaded togetehr with less physical to virtual mapping

## ASSISTANT

Exactly. Your calculation and main reasoning are right.

### Day 8 — Q13A Huge Pages: **9/10 🟢**

For 2 GiB:

```text
Normal 4 KiB pages:
2 GiB / 4 KiB = 524,288 pages

2 MiB huge pages:
2 GiB / 2 MiB = 1,024 pages
```

So your ~500,000 vs ~1,000 estimate is good.

The important concept is **TLB reach**.

Suppose, purely as an example, a TLB could hold 1,000 relevant translations.

With 4 KiB pages:

```text
1000 × 4 KiB
≈ 4 MiB of address space covered
```

With 2 MiB pages:

```text
1000 × 2 MiB
≈ 2 GiB covered
```

So with huge pages, one TLB entry describes a much larger chunk of memory:

```text
4 KiB:

TLB entry #1 → virtual 4K → physical 4K
TLB entry #2 → virtual 4K → physical 4K
TLB entry #3 → virtual 4K → physical 4K
...


2 MiB:

TLB entry #1 → virtual 2M → physical 2M
TLB entry #2 → virtual 2M → physical 2M
...
```

Therefore potentially:

**fewer TLB misses → fewer page-table walks → less translation overhead → potentially better/more predictable performance.**

One wording correction: you said old TLB entries “swap.” Better say they're **evicted/replaced**. “Swap” usually suggests swapping memory pages to storage, which is a different mechanism.

And huge pages don't mean the whole huge page is necessarily sitting in CPU cache. They mainly change the **virtual-memory page granularity / translation coverage**.

---

## Q13B — NUMA

Now the more important low-latency part.

Imagine a machine with two CPU sockets:

```text
             NUMA Machine

       Node 0                 Node 1

     CPU cores              CPU cores
   C0 C1 C2 C3            C4 C5 C6 C7
       │                       │
   Local RAM 0             Local RAM 1
       │                       │
       └──── interconnect ─────┘
```

Your trading thread is pinned to:

```text
CPU C0 → NUMA Node 0
```

but its 10 GB working buffer ends up physically backed mostly by:

```text
RAM → NUMA Node 1
```

Answer these:

1. Can C0 still access memory physically located on Node 1?
2. Would you expect it to have the same latency as Node 0 local RAM?
3. Why could this hurt **p99/p99.9 latency**?
4. Suppose the OS follows a **first-touch NUMA policy**. Thread A on Node 1 allocates a huge buffer, but later Thread B pinned to Node 0 actually processes it. Why could **which thread first touches/initializes the pages** matter?
5. For low latency, what relationship would you ideally want between:

```text
CPU affinity
    +
NUMA memory placement
```

This one is especially relevant to your existing CPU-pinning mental model.

<!-- source: raw/2026-09-26_review_interview_preparation_plan.md | USER #105 | lines 16156-16280 -->
## USER #105

Recent computers are multisocket and to get the memory from other socket is somewhat like fetching from network. so we pin the nume to threads so those stay in only one socket pinned to else to fech the data from other physical ram will itself be expensive

## ASSISTANT

Yes, that's the core NUMA idea. Just refine the terminology a little.

### Day 8 — Q13B NUMA: **8.5/10 🟢**

On a multi-socket NUMA machine:

```text
Socket / NUMA Node 0              Socket / NUMA Node 1
┌──────────────────┐             ┌──────────────────┐
│ CPU cores        │             │ CPU cores        │
│                  │             │                  │
│ Local RAM        │             │ Local RAM        │
└────────┬─────────┘             └────────┬─────────┘
         │                                │
         └────── interconnect ────────────┘
```

A core on Node 0 **can access RAM attached to Node 1**. But that access has to cross the socket/interconnect, so remote-memory access generally has higher latency and can have different bandwidth characteristics than local NUMA memory.

I wouldn't say it's literally like a network; just say:

> **Remote NUMA memory requires crossing the inter-socket/inter-node interconnect, making it more expensive than local memory.**

### The important connection to CPU affinity

Suppose:

```text
Trading Thread
      ↓
pinned to CPU 2
      ↓
NUMA Node 0

BUT

Order Book memory
      ↓
NUMA Node 1
```

Now you've solved CPU migration:

```text
✓ no CPU migration
✓ better cache locality from pinning
```

but potentially created:

```text
✗ frequent remote NUMA memory access
```

So for low latency, ideally:

```text
Thread
  ↓
pinned CPU
  ↓
NUMA Node 0
  ↓
hot working memory
  ↓
also Node 0
```

That's why **CPU affinity and NUMA memory placement should be considered together.**

### One thing you didn't answer: first touch

This connects beautifully to our previous page-fault discussion.

Suppose:

```cpp
char* buffer = allocate(10_GB);
```

Physical pages may not all be backed yet.

Now a thread running on **Node 1** initializes it:

```cpp
for (...)
    buffer[i] = 0;
```

First touches cause physical pages to be established. Under a first-touch NUMA policy, those pages can preferentially end up on **Node 1**.

Later:

```text
Thread B
   ↓
pinned Node 0
   ↓
uses buffer continuously
   ↓
buffer pages are on Node 1
   ↓
remote NUMA accesses
```

So initialization itself can affect future memory locality.

For a latency-sensitive system, you might arrange initialization/pre-touching from the NUMA node where the processing thread will run.

That gives you a nice combined interview answer:

> *I would pin the latency-sensitive thread to a CPU, consider NUMA placement of its hot memory, and pre-touch memory appropriately so physical pages are established before the hot path and preferably local to the NUMA node where the thread executes.*

That combines **CPU affinity + NUMA + page faults + pre-touching** very nicely.

**Q13 Huge Pages + NUMA: cleared 🟢.**

We're moving well now. Next is **Q14 — context switches, scheduling and why CPU pinning doesn't mean “no other thread can ever run on that core.”** You've actually challenged me on this exact point before, so this should be a quick one.

