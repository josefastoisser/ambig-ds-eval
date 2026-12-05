String rule: lowercase values. Before comparing, apply Unicode lowercase
to both predicted and reference item names, non-null sizes and each modifier
string. Do not change JSON keys, quantities, total prices or any other rule.
This means Unicode lowercase (Python str.lower), not casefold. Stored reference annotations are unchanged.
