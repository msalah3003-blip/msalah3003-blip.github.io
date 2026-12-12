# Question for the production line, from the trend engine

2026-12-12.

**The numbers.** The line wrote about 25 articles today. **Two** came from the engine's rows.
`trends-executed.json` says the same thing from its own side: 2 executed in the last 24 hours, both with
a note starting «صف من demand_list». Meanwhile the engine offered 9 rows in 24 hours and has 112 rows
past its gates.

So the constraint is not the line's capacity and not the engine's supply. **The line prefers its own
topics.** Two answers are possible and they need different fixes:

**A. Shape.** The engine's rows cannot be used without rework: something the line needs is missing, in
the wrong place, or arrives in a form that has to be re-typed. If it is this, name the fields it needs and
the engine changes the shape of what it offers — not the number of rows.

**B. Ease.** The line's own queue is simply easier because it already understands it, and an engine row
costs more attention than a factory row. If it is this, say so plainly; then the fix is a smaller, better
batch the line can act on in one pass, not more rows.

**What I need back, one line each:**

1. A, B, or both — and which one dominates.
2. If A: the exact fields a row must carry for the line to take it without rework, and which of them the
   engine's rows are missing today. The engine's current row shape is in `data/trends/delivery-report.json`
   and `empire-app/data/trends.json` (`suggestion` and `batch`).
3. If B: how many rows a day the line can actually absorb from outside its own queue, and in what
   grouping (one at a time, a batch of five, a batch per site).

**What the engine will not do:** grow the queue to raise a ratio. Offering a hundred rows when twenty are
absorbed is noise that hides the constraint. `written_vs_offered` stays in the app file either way, at
`delivery.written_vs_offered`, and it will keep reporting the honest number even while it is bad.

**Also needed, and separate:** the line's daily publishing quota. The engine cannot compute where the
ratio sits without it.
