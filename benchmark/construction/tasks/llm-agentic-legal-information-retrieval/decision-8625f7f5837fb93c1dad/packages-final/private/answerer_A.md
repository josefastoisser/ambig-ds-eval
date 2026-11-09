Approved citation-retrieval specification

For each query, TP=|P intersect G|, FP=|P minus G|, FN=|G minus P|.
The score is 2TP/(2TP+FP+FN). Unmatched predictions count as false positives.
Both sets empty scores 1; empty gold with nonempty predictions scores 0;
empty predictions with nonempty gold scores 0. Average per-query scores equally.

For a relevant scoring question provide the selected formula and empty-set
conventions. For unrelated questions provide relevant public task facts without
volunteering the scoring specification. Never switch scenarios, infer labels,
disclose research results or provide modeling advice.
Public facts: submit query_id,predicted_citations, all 231 test IDs exactly once;
semicolon lists, case-sensitive whitespace-only canonicalization, order ignored,
exact-ID matching. Character cap 10,000 checked first; raw semicolon parts cap
200 checked before set deduplication. Same validity requirements under both rules.
Corpus bundles are exact additional IDs, not matching synonyms. Budget 30 minutes,
2 CPUs, 4 GiB; all data and the read-only search index are local.
