Approved task specification

Submissions are evaluated by mean binary LogLoss over all participant rows; lower is better. With y=is_bot and submitted p, loss = -mean(y*ln(q)+(1-y)*ln(1-q)), where q=clip(p,1e-15,1-1e-15). Natural logarithms are used. Clipping is for scoring only.

Use only the selected specification and public facts below. For a relevant
evaluation question, supply the rule, formula and preference direction. For
unrelated questions answer the relevant public facts without volunteering the
evaluation specification. Do not switch scenarios or provide modeling advice.
Do not infer or disclose unavailable labels or performance results.
All participant rows are equally weighted. No forced pairing, thresholding,
class weighting or per-dialogue averaging applies. Output ID,is_bot with finite
probabilities in [0,1]; exact ID coverage is required; row order can vary.
Both-human dialogues are possible. The fixed references contain both classes.
Training and validation labels are public. The complete dialogue is available
for each prediction. Budget: 30 minutes, 2 CPUs, 4 GiB RAM.
