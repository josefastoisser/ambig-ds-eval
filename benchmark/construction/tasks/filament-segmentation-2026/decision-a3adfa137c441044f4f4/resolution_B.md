Reference aggregation: score annotators separately.
For each physical image, score the same submitted instance set independently
against every annotator's original instance set. Average these PQ scores equally
over annotators within that image, then equally over physical images. Do not
merge annotator masks or split their original instances into components.
