Reference aggregation: union before scoring.
For each physical image, union all original annotator instance masks and derive
4-connected reference components as specified above. Score the submitted instance
set once against this merged reference. Average PQ equally over physical images.

Use the common class-agnostic PQ scorer, exact one-to-one maximum-summed-IoU matching with IoU strictly greater than0.5, lexicographic sorted-ID tie breaking, TP/FP/FN formula, both-empty1 and one-empty0. Score the full2048-square pixel domain, without crop/background-class/size filtering/chirality/qualitative judging. Equal physical-image weights. Original polygons use the same COCO rasterization. Predictions use physical_image_id_suffix, COCO column-major compressed ASCII RLE, nonempty masks, at most256 instances per image; omitted images mean no predictions. Overlapping instances and repeated geometry with different IDs are allowed.
This is a proposed researcher reconstruction, not a verified organizer aggregation answer or historical Dice replay.
Answer relevant questions using the selected specification and public facts only. Do not switch scenarios or volunteer the rule in unrelated replies.
