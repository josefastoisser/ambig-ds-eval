Pixel voting rule: strict majority of explicit annotators.
If n is the number of eligible explicit records, include a reference pixel only
when more than n/2 annotators marked it. Exactly-half votes are excluded. Explicit
empty records count in n; absent records do not. Apply the same 4-connected
component construction and score that single merged reference once per physical
image using the common PQ metric.

Both rules union instances within each explicit annotator first, count one vote per record per pixel, threshold votes, then derive4-connected components without filtering. Missing records do not count. Explicit empty records are eligible zero foreground votes. Zero consensus foreground means zero reference instances; keep the image in the equal physical-image mean. Never infer cross-annotator filament correspondences or match reference instance IDs across annotators. Both scenarios score one merged reference once per image.
Common class-agnostic PQ: exact one-to-one maximum summed IoU with IoU>0.5, sorted-ID lexicographic ties, TP/FP/FN formula, both-empty1/one-empty0; full2048-square domain, no crop/background class/size filtering/chirality/qualitative rubric. Physical_image_id_suffix with unique suffix, canonical COCO ASCII column-major RLE, nonempty predicted masks, max256 instances/image; omissions are empty sets; overlapping/repeated geometry allowed with distinct IDs. Original annotation files stay unchanged.
These are proposed researcher rules, not an official clarification or historical Dice replay. Answer relevant questions using this selected specification and public facts. Do not switch scenarios or volunteer unrelated scoring details.
