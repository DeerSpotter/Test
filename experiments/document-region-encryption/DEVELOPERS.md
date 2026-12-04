# To the next developer who opens RegionVault

Imagine standing on a document so large that a single letter is taller than you.

Someone asks you to find the pressure limit for Connector A. You walk across a table and find **42.7**. Easy.

Then you look up. The units are in the column heading. A footnote limits the reading to one test condition. The next revision changes that condition. Somewhere along the way, you cross a row containing information you were never supposed to see.

How would you have taken that journey if every part of the document stayed encrypted until you had a reason and permission to read it?

That question grew out of our first experiment with a tiny reader in Godot. Today it connects computer vision, cryptography, document layout, networking and the way AI systems decide what to look at next.

**The challenge is to make the journey smaller without losing the meaning of the answer.**

## A discovery worth building on

In one experiment, we provisioned 512 key shares for each simulated reader. Its entire journey needed ten. Delivering shares as the reader moved cut measured network traffic by roughly 42–45% at peak concurrency in that local comparison.

Then we tried to predict where the reader would go. Straight paths sometimes got faster. When readers changed direction, the system could spend time decrypting information nobody ever looked at.

That failure gave us a much more interesting question. Can a system anticipate what someone might need while waiting for them to actually ask before releasing the key?

## Your first challenge

Build a synthetic two-page fixture that makes a confident reader give the wrong answer.

Put the same number in two rows with different units. Move one condition to a footnote on the next page. Give one reader permission to see that condition and withhold it from another. Add a second revision that changes only the footnote.

Write down the correct behavior before implementing your idea.

- The first reader gets the value, unit, condition, revision and source locations.
- The second learns that the answer is incomplete without receiving the restricted condition.
- Switching revisions invalidates any answer that depends on the old footnote.
- A reviewer can trace every disclosed region back to the question that required it.

If your contribution catches a wrong answer we would otherwise have trusted, that is progress worth publishing.

## Pick a question that keeps bothering you

| If you enjoy | Try solving this |
|---|---|
| Simulation and graphics | Can you replay a reader’s journey over a synthetic drawing and show exactly when each region became visible? |
| AI and document understanding | Can a reader jump from a value to a distant footnote by following meaning instead of predicting the next coordinate? |
| Cryptography | Can a recipient verify the revision and context of a disclosed measurement while unrelated regions remain encrypted? |
| Systems programming | Can a surprise foreground request take priority over a prediction already in flight? Account for every late byte. |
| OCR | Can you recover more difficult readings while catching a missing minus sign even when two engines agree? |
| Experimental design | Can you find the point where fetching a whole authorized page beats following the reader? |

## Leave a trail someone else can follow

Start with one question, one small fixture and a result that could prove your idea wrong. Describe what the reader needed, what it actually saw, what remained private and where your approach failed. Keep the simplest working comparison.

The original simulation gave us a way to visualize the problem. You are free to find a better representation. The part worth carrying forward is the question of what the reader truly needed to know.

**A great first contribution might be a single page that changes how we read every page after it.**

Read the [agent handoff](AGENTS.md), [research findings](FINDINGS.md), [measurement corrections](benchmarks/prepared.md) and [application catalog](USE_CASES.md). The challenges above are open research ideas. The current handoff allows preparation only. Leave benchmarks stopped until the user authorizes execution.
