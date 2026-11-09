String rule: lowercase values. Before comparing, apply Unicode lowercase
to both predicted and reference item names, non-null sizes and each modifier
string. Do not change JSON keys, quantities, total prices or any other rule.
This means lowercase, not casefold; the local implementation is CPython 3.12
with Unicode data 15.0.0. Stored reference annotations are unchanged.
