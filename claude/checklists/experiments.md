# Experiments

Running experiments: getting a run to finish, and trusting it when it does.

## Run the small thing instead of writing about it

A number that does not fit the story, "is X or Y better?", a mechanism claimed twice and tested zero times — each is an arm, not an opinion. One contrast, matched on everything else, an arm that can lose, reported whichever way it came out.

## Pilot in two stages, both hard gates

A single pilot cannot clear both things a pilot is for, because `n=1` does not validate scaling — memory and length failures first appear around `n≥4`, which is above every size a one-sample pilot reaches. A run that clears a one-sample gate and goes straight to full scale can still OOM at hour three.

**Stage one, `n=1–2`, for correctness.** Every stage — parse, audit, render, compute, measure, report — runs end to end and is eyeballed this session, on this code. This proves the pipeline computes something, and nothing about whether it survives volume.

**Stage two, `n≥4` or the largest subsample you can afford, for memory and length.** Watch peak RSS and the longest rendered input, not just the exit code. Nothing goes to full scale until stage two has passed.

Audit the input for truncation, chrome and placeholder tokens, **with counts**, before any stage consumes it. Freeze rendering rules, prompt hashes, thresholds, the prediction and the planned `n` in a manifest before the first scored call — the prediction goes there rather than in chat, because a result that could not have come out differently was not an experiment (`research.md`). Give every spending stage a `--dry-run` you actually read.

## Contamination invalidates a run before it starts

The input audit above catches formatting damage; it says nothing about validity. The failures that quietly void a whole run are eval items already present in pretraining or finetuning data, few-shot exemplars that overlap the test set, and prompts reused across conditions that will later be compared.

Record the dataset and split hashes in the manifest alongside the prompt hashes. State the contamination check you ran — canary strings, n-gram or embedding overlap against the finetuning data — or state explicitly in the manifest that none was possible and that the numbers carry that caveat. Draw few-shot exemplars from a pool disjoint from the test items, and never reuse a test item across two conditions you intend to compare.

## Repeat with me: fail fast! Fail in five minutes, not at hour three

Before generating: endpoint health, disk for 3× projected output, memory against the readers' budgets, auth. Estimate dollars, GPU-hours, peak RSS and tokens out loud.

Debug on one-sample runs or fixtures — never by relaunching the full run with a print added. Validate outputs as they land. Prefer append-only resumable pipelines whose resume keys include the prompt and config hashes, so a reworded prompt invalidates stale rows rather than silently reusing them.

**Spend gate.** Estimate from actual rates. Under $100, run now and report the estimate with the result. $100 or more, propose and wait. Pre-paid cluster allocations skip it.

**A run of a night or longer gets its own review before launch.** Spec and report all the work up to pressing play, iterate until Yulong is happy with what is about to run, then launch. While it runs, sanity-check the outputs yourself instead of asking him to watch; if he wants to see the run, the spec asks for a short script that shows it in a separate terminal.

## Resource choices are decided and recorded

Concurrency is a decision about what else shares the box, not a number to maximise — so the manifest states the concurrency level chosen and what else was running on the box while the run held it. A level nobody wrote down cannot be blamed for the OOM afterwards.

Be aware of: GPU, CPU, memory, disk, memory bandwidth, financial cost, rate limit, time cost.

- **Memory-heavy or long-lived** (past ~2 GB RSS or ~1 h) goes to the queue, whose cgroup caps are what stop the box OOMing.
- **Pure API fan-out** runs backgrounded from the main context, where a queue only adds latency.
- **Never launch detached work inside a subagent** — its children are orphaned when the turn ends, and the agent reports success regardless.
- Check a group's parallelism before submitting a fan-out.
- Parallelise embarrassingly parallel loops by default. Sequential only for real ordering dependencies, shared mutable state, or OS-level exclusivity.
- Cache on a key that includes everything that changes the answer: prompt, model, sampling parameters, config. A cache keyed on too little is worse than none.
- Disk: 3× projected output, checked before starting. Rate limits: know the ceiling and the retry policy before the fan-out, not after the 429s.

## Choosing the runner

The question is API-bound, GPU-bound, or memory-heavy — then route:

| Shape | Runner |
|---|---|
| API fan-out over many samples | backgrounded async from main context, batch APIs where latency allows |
| GPU, short | Modal |
| GPU, long or interactive | RunPod |
| Cluster allocation | SLURM |
| Anything past ~2 GB RSS or ~1 h | the local queue (pueue, via `jexp`), for its caps |
| Evals | Inspect AI, watching `max_samples`, `max_connections` and `stop_reason` |

**Launch through `runrec`.** `runrec launch --slug S --backend {local,modal,runpod} --api-cap USD -- CMD` writes the run directory, its launch record and the repo's `out/runs.jsonl` line before anything spends; a Modal or RunPod launch also needs `--cost-cap`, `--rate` and `--max-idle`, or it is refused. `runrec board` answers "what is running, how long, at what cost". Usage: `docs/runrec.md`.

## Say which kind of run it was

Sweeping variants is fine and often the point, but **the winner is a hypothesis, not a result** — it needs fresh episodes before it is quoted. Say explicitly whether a run was exploratory or confirmatory.

**One draw at temperature above zero is a sample, not a number.** Any stochastic run quoted as a result was either repeated across a stated number of seeds — at least two, the floor `results-analysis.md` sets and the one place to change it — with the variance reported, or run at temperature 0 — and the report says which of the two it was. A single nondeterministic draw quoted as a result is the cheapest way to publish noise.

Keep pinned revisions, seeds, prompt hashes and rendered inputs. Delete guard machinery that has broken more of the last ten runs than it caught problems in — counted from the run log, not from memory, because a guard is remembered by its last save and forgotten for every hour it cost.

**The output directory explains the experiment on its own** to a capable colleague who has never seen it. What counts as an output rather than scratch: `results-analysis.md`.

## Sample size is a stop rule written before the first wave

**Size a run by simulation, for power on the headline contrast, before the first wave.** Write down the headline contrast (what the report leads with, at its unit of analysis), the smallest difference worth detecting, the power wanted, the interval method, a floor on each class and on rollouts per task, the step size and a dollar cap. Then simulate the whole pipeline, analysis included, over a grid of tasks × repeats, with inputs from a pilot or earlier run: base rates, the two methods' joint verdict table per class, and a task-level random effect for within-task correlation. Take the smallest design that reaches the power wanted, and check the interval's coverage in the same simulation. A half-width target is not a power target: at ±h, a paired test has about 80% power only for differences of 1.4h or more, so detecting 0.05 needs about ±0.035. Never compute power from the observed effect afterwards. Hitting the cap before the target is reported as underpowered, not quietly extended. A contrast whose interval straddles 0 and is wider than the target is also reported as underpowered, not as "no difference", and the report names the design (tasks × repeats) that would reach the target (Yulong, 2026-12-09).

**Repeats per task stop paying once within-task noise is small beside between-task spread.** Variance of a task-clustered mean is (Var between tasks + mean within-task variance / m) / n_tasks, so repeats shrink only the second term; going from 1 to 2 repeats removes at most a third of the variance. Estimate both components from a pilot and spend on the larger one; with ~12 tasks, add tasks rather than repeats. When tasks can be added, the cost-optimal repeats per task is m = √((cost of a new task / cost of a rollout) × (1 − ρ) / ρ) for intra-task correlation ρ. Analyses that need several rollouts per task (per-task effects, same-task placebos, within-task splits) set a floor of 3 whatever the formula says. Tasks built from one template count as one cluster.

**Small samples and few clusters need intervals that keep their coverage.** Treat rollouts of one task as one unit: a Wilson interval on rollouts pooled across tasks, or any pooled standard error, is too narrow when tasks repeat. Percentile bootstraps under-cover at small n and with few clusters (a dozen tasks), and normal intervals collapse at rates of 0 or 1. There, prefer a clustered Bayesian interval (Beta-Binomial over tasks; Dirichlet over the confusion matrix for TPR×TNR) or, failing that, show the bootstrap's coverage in the sizing simulation.

**Stop on width or at a fixed size, never on significance.** Collecting until a difference turns significant inflates false findings. Stopping at a pre-registered width is the standard precision rule, but near rates of 0 or 1 the width tracks the estimate, so the simulation checks coverage under the rule. To look at the estimate itself between waves, use an anytime-valid confidence sequence or a group-sequential design with alpha spending, fixed before the first look.

**Grow in full passes and never select on the outcome.** Each wave adds the same number of repeats to every task; topping up only the tasks that produced positives, or duplicating minority rows, changes the population the result describes. A minority class that stays scarce is fixed by more passes, more tasks, or a design that yields it by construction (a control arm gives negatives), not by reweighting.

**Monitoring only part of one class is a valid case-control design, under conditions.** When running the method under test is the cost, monitor every rollout of the scarce class and a uniform random subset of the other: the nested case-control design from diagnostic-test statistics. It is valid when the fraction is fixed before any method output is seen and recorded; sampling is uniform within the class, inside each task so that no task loses a class by accident; every compared method runs on the same subset; and the bootstrap still resamples whole tasks with their subsets. TPR, TNR, their product and AUROC then need no correction, though the subsampled class's rate gets wider by about 1/fraction. Precision, accuracy, F1 and the positive rate need 1/fraction weights, and base rates come from the full labelled set. Selecting rows after seeing method outputs is verification bias and cannot be corrected.

**Sources.** Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024): within- versus between-question variance, clustered and paired standard errors, sample size for a paired difference. Agarwal et al., [Deep RL at the Edge of the Statistical Precipice](https://arxiv.org/abs/2108.13264) (NeurIPS 2021 Outstanding Paper): few runs per task, resampling tasks versus runs. Card et al., [With Little Power Comes Great Responsibility](https://aclanthology.org/2020.emnlp-main.745) (EMNLP 2020): power by simulation. Bowyer, Aitchison and Ivanova, [position paper on small-sample error bars](https://arxiv.org/abs/2503.01747) (2025): Wilson and Bayesian intervals, clustered Beta-Binomial. Truong and Koyejo, [AI Measurement Science](https://aimslab.stanford.edu/textbook/AI-Measurement-Science.pdf) (2025): variance components and D-studies. Steinberg, Fine and Chappell, [case-control designs for diagnostic accuracy](https://pmc.ncbi.nlm.nih.gov/articles/PMC3668447) (2009), and Biesheuvel et al., [reweighting in case-control studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC2500041) (2008): which metrics survive subsampling one class.

## Report what happened

Every condition, including the ones that did not work. Never quietly drop a failed condition, an outlier or a null result. Every surprise named in the report carries either a linked follow-up or a stated reason for not pursuing it — offering an explanation instead of either is the explaining-away this rule forbids.

## Related

Choosing what to run and designing it: `research.md`. Analysing and reporting what came back: `results-analysis.md`. Queue commands, caps and sandbox failure modes: the `jobs` skill.
