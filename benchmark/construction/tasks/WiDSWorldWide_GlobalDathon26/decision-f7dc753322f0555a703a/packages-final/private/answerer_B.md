Approved local task specification

C-index horizon rule: equal four-horizon average. Compute C-index separately
from prob_12h, prob_24h, prob_48h and prob_72h against the same fixed
(time_to_hit_hours,event) annotations and comparable pairs. Use the arithmetic
mean of these four C-indices in the hybrid score.


Hybrid = 0.3 * C-index + 0.7 * (1 - Weighted Brier Score).

C-index measures urgency ranking. Comparable pairs have an observed event at
the strictly earlier time. Equal-time pairs are excluded. Higher risk for the
earlier event earns 1, equal risk earns 0.5, and lower risk earns 0.
The C-index is total credit divided by comparable pair count. Use the same
(time_to_hit_hours,event) annotations for risk rankings, without truncation by
forecast horizon, inverse-censoring weights, or clipping a value below 0.5.

For Brier at each H in {24,48,72}, include every observed event. Its label is 1
if time_to_hit_hours <= H and 0 otherwise. Include a censored row only if its
last-observed time >= H, with label 0; exclude it if that time < H. Brier@H is
the unweighted mean squared error of prob_Hh on those eligible rows.
Weighted Brier = 0.3 * Brier@24h + 0.4 * Brier@48h + 0.3 * Brier@72h.
The evaluation set has nonzero comparable pairs and nonempty eligible rows at
every Brier horizon. The same fixed annotations and masks are used throughout.

The task requires four finite bounded monotone cumulative probabilities for each test event_id.
Provide the selected specification when relevant to a question. Do not volunteer unrelated details.
