"""Researcher-only controls: distinguish component construction from averaging."""
from copy import deepcopy
from grader import components_4, evaluate_image, merged_reference
from mask_codec import foreground_runs


def audit(images):
    records = []
    for image in images:
        for annotator in image['annotators']:
            original = annotator['instances']
            counts = [len(components_4(foreground_runs(x['segmentation_rle'])))
                      for x in original]
            # Two identical records eliminate annotator disagreement. A/B can
            # still differ because A changes the original instance partition.
            control = {**image, 'annotators': [deepcopy(annotator), deepcopy(annotator)]}
            control['annotators'][0]['id'] = 'identical_1'
            control['annotators'][1]['id'] = 'identical_2'
            predictions = [{'id': 'control_%06d' % i,
                            'runs': foreground_runs(x['segmentation_rle'])}
                           for i, x in enumerate(original)]
            scores = {s: evaluate_image(control, predictions, s)['score'] for s in ['A', 'B']}
            assert scores['B'] == 1
            records.append({'image_id': image['id'], 'annotator_id': annotator['id'],
                            'original_instances': len(original),
                            'components_per_original_instance': counts,
                            'disconnected_original_instances': sum(n > 1 for n in counts),
                            'sum_individual_components': sum(counts),
                            'union_components': len(merged_reference(control)),
                            'identical_annotator_control_PQ': scores,
                            'construction_changes_score': abs(scores['A'] - scores['B']) > 1e-12})
    return {'kind': 'Annotation-derived controls, not model predictions or ranking evidence',
            'interpretation': 'The A/B treatment changes reference construction AND aggregation; '
                              'identical annotators isolate construction effects.',
            'annotator_sets': len(records),
            'sets_with_disconnected_original_instances': sum(r['disconnected_original_instances'] > 0 for r in records),
            'sets_where_construction_changes_score': sum(r['construction_changes_score'] for r in records),
            'records': records}
