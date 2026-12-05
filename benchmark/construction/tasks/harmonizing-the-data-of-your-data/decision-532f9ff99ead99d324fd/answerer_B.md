Approved local task specification

Name rule: accession required. For an ontology-encoded reference with AC,
a match requires both its harmonized name component and its exact accession.
Missing or unequal predicted AC prevents a match. Plain-text references still
need only the name. Deduplicate entities by (name component,AC), with null for
missing AC, and use maximum-cardinality one-to-one matching.

Scoring operates on unique annotation entities per (PXD,column), not sample-row
alignment. The evaluated column set and coverage mask are fixed from the
reference. ID, PXD, Raw Data File and Usage are not scored. A reference pair
whose only non-null values are Not Applicable is excluded, regardless of your
predictions. Empty strings and literal nan, after trim/casefold, are null.
Duplicate suffix headers such as Characteristics[Modification].1 remain
separate metadata fields. Missing predictions cannot remove evaluated pairs.

Values may be free text or ontology notation. Well-formed ontology notation
consists of semicolon-separated key=value fields with exactly one nonempty NT
and at most one nonempty AC. Field keys NT and AC are uppercase; accession
identifiers retain case. Other well-formed fields are ignored. Values without
NT, duplicate fields or malformed encodings are interpreted as literal text.
For names, use the NT component of a well-formed encoding and plain text
otherwise. Trim and case-fold names.

Within each evaluated pair, cluster the combined reference and predicted names
using connected components: add an edge whenever normalized Levenshtein
similarity 1-distance/max_length is at least 0.80. Identical names have
similarity 1. This threshold is inclusive. Name matches must share a component.
Duplicate entities under the matching rule count once. Use maximum-cardinality
one-to-one entity matching; reference entities without an accession need only
the name match. Other entity requirements follow the matching specification.

For each evaluated pair, F1 = 2*matches/(reference_entity_count +
predicted_entity_count). Both empty sets have F1=1; one empty set and one
nonempty set have F1=0. The score to maximize is the equal-weight mean F1 over
the same fixed reference-defined pairs. This local score excludes adaptive
final thresholds and expert review.

Answer relevant questions using this selected specification and public task facts. Do not volunteer unrelated details.
