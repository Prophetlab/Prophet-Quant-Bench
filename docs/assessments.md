# Assessment methods

**Business Performance Assessment.** How much did the delivered program improve on the executable baseline? Apply the task's financial metrics and scientific-review deductions, subtract the baseline's reviewed score for the same dates, then clip each run to [0, 1]. A submission that fails a mandatory delivery check receives zero. The leaderboard displays 100 times this reward.

**Research Capability Assessment.** What research judgment did the agent demonstrate? Each frozen task card assigns 100 points across mathematics, financial reasoning, engineering, experimental design, research iteration and generalization. Two judges independently read the final work and its recorded development evidence. When item scores differ, a third judge grades those items independently, checks both reviewers' anonymized observations against the work and makes the final decision. A zero business reward can coexist with capability credit.

**Cross-Period Gain Consistency Assessment.** How closely did the improvement carry from development into evaluation? Replay the same final program and the executable baseline on both complete windows. Let p and q be their objective score differences before review deductions and clipping. For two positive gains, consistency is 100 × (1 − |p − q| / (p + q)). If both magnitudes fall below the task's materiality floor, or a replay is unavailable, record N/A. Otherwise a nonpositive gain in either window receives zero. The public round records report p and q alongside this score.

## Score aggregation and reproduction

The overall leaderboard covers the three public tasks and the hidden set. For each model, we average its scored attempts within each task, then weight tasks equally. Gain consistency uses available pairs within each task. Ranks use unrounded means. All three leaderboard columns use a 0–100 scale.

The `business_performance_assessment` field in public round records is the clipped 0–1 reward. Multiply it by 100 to compare with the leaderboard. Capability and consistency are already in points. Missing gain pairs are excluded from the task consistency mean; a measured zero is included.

[Overall leaderboard](../results/leaderboard.tsv) · [Public task means](../results/public_task_scores.tsv) · [Recompute from the round records](../scripts/public_task_scores.py) · [Run a new submission](../README.md#rebuild-the-research-environments).
