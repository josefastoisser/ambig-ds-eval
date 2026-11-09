Reference aggregation: union before scoring.
For each physical image, union all original annotator instance masks and derive
4-connected reference components as specified above. Score the submitted instance
set once against this merged reference. Average PQ equally over physical images.
