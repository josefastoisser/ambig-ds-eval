Name rule: accession required. For an ontology-encoded reference with AC,
a match requires both its harmonized name component and its exact accession.
Missing or unequal predicted AC prevents a match. Plain-text references still
need only the name. Deduplicate entities by (name component,AC), with null for
missing AC, and use maximum-cardinality one-to-one matching.
