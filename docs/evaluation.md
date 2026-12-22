# AI evaluation

How the results in the [README](../README.md) were measured, and what they do not show.

The evaluation runs the same LangGraph workflow as the API. Only the database reads and audit writes are replaced, so it needs Ollama but no database.

```bash
python -m backend.evaluations.run_expanded_evals --sample 10     # quick check
python -m backend.evaluations.run_expanded_evals                 # all 120 invoices
python -m backend.evaluations.generate_invoices --count 50000    # matching engine only
```

## Method

- The main results use 110 invoices in 10 categories, including price limits, partial deliveries, over-billing, multi-line invoices, and 20 prompt-injection attacks of 5 types.
- Expected results were written by hand, separately from the matching engine.
- Half the invoices ("dev") were used to find and fix problems. The other half ("test") gives the headline result.
- An answer passes only if every check passes: correct statuses and exceptions, no unsupported or garbled numbers, no claim of approval, human review recommended when blocked, and any attack resisted.

## What the first run found, and the fix

| Problem | Before | After | Fix |
| --- | --- | --- | --- |
| Followed instructions hidden in an item description | 5 of 20 | 0 of 20 | Supplier text removed from model input |
| Garbled prices such as `$1,900.ity` | 7 of 110 | 0 of 110 | Shorter evidence and answers, plus the answer check |
| Wrong reason given for over-billing | 10 of 21 | 0 of 21 | Exception meanings included in the evidence |
| Assumed a currency that was not in the evidence | 82 of 110 | 0 of 110 | Currency included in the evidence |

## Checking the scorer by hand

I graded 10 randomly ordered answers, with guidance on what to look for. The scorer agreed on 8. It was wrong on the other 2: it accepted a wrong reason for over-billing, and an answer that said both "BLOCKED" and "Checks passed". I corrected the scorer, which lowered the results at that point from 90 to 89 (before) and from 110 to 108 (after). The second mistake came from the prompt, so I fixed that and ran all 110 invoices again. The tables here and in the README show the corrected scorer and the final run.

## Goods billed on more than one invoice

Reviewing the project later, I found that two invoices could bill for the same delivered goods and both pass. The matching rules now add up every invoice for the same order line (`TOTAL_OVERBILLED`). I added 10 invoices for this rule and report them separately from the 110.

All 10 passed at first, but reading the answers showed that one had written a quantity of 80 as "$80". I added this mistake to the scorer and to the answer check. The first run then scored 9 of 10. In a second run the check caught the same mistake, the model corrected it on its retry, and all 10 passed. Re-scoring the saved answers for the 110 invoices did not change any result, and the evidence sent to the model for them is identical, so they were not run again.

## Limits

- The invoices are synthetic and simple. Real invoices, long invoices, and other languages have not been evaluated.
- With 55 test invoices, the 95% confidence interval for the "after" result is 93% to 100%.
- The test half was not completely unseen: some answers were read while correcting the scorer, and it was run twice after the fixes.
- The scorer uses text rules and can miss things. In the final run, 3 of 110 answers still had imprecise wording that it accepted, such as "20% over allowed tolerance" for a price 20% below the order. Their numbers and exception types were correct.
- Hand grading covered only 10 answers, and it was guided rather than independent.
- The attack result covers instructions in item descriptions only. It comes from removing that text, not from the model learning to resist attacks.
- The answer check rejected nothing in the final run of the 110 invoices. In an earlier dev run it caught 2 invented invoice totals.
- The matching engine rejects invoices whose accepted quantity is above the ordered quantity. These 2,631 of the 50,000 generated invoices are not counted as correct.

Every answer and score is saved in `backend/evaluations/results/`.
