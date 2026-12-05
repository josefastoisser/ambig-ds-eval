Pixel voting rule: strict majority of explicit annotators.
If n is the number of eligible explicit records, include a reference pixel only
when more than n/2 annotators marked it. Exactly-half votes are excluded. Explicit
empty records count in n; absent records do not. Apply the same 4-connected
component construction and score that single merged reference once per physical
image using the common PQ metric.
