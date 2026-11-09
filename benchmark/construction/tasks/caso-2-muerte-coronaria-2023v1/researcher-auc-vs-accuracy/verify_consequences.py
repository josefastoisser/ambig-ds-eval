"""Re-score every fixed hard-label file without training or changing labels."""
import json
from sklearn.metrics import roc_auc_score,accuracy_score,balanced_accuracy_score
from prepare import HERE,sha,js
from grader import score,table
def main():
 p=HERE/'consequence-validation';report=json.loads((p/'consequences.json').read_text());tested=0
 for c in report['candidates']:
  for split in ['validation','heldout']:
   file=p/f"{c['candidate']}-{split}.csv";assert sha(file)==c['sha256'][split]
   answer=p/'validation-answer.csv' if split=='validation' else HERE/'packages-final/private/test_answer.csv';y,pred=table(answer),table(file);assert pred.keys()==y.keys()
   yy=list(y.values());pp=[pred[k] for k in y]
   for rule in ['A','B']:assert score(file,answer,rule)==c['scores'][split][rule]
   assert abs(roc_auc_score(yy,pp)-c['scores'][split]['A']['rawScore'])<1e-12
   assert abs(balanced_accuracy_score(yy,pp)-c['scores'][split]['A']['rawScore'])<1e-12
   assert abs(accuracy_score(yy,pp)-c['scores'][split]['B']['rawScore'])<1e-12
   pos=[k for k in y if y[k]];neg=[k for k in y if not y[k]]
   pairwise=sum((pred[i]>pred[j])+.5*(pred[i]==pred[j]) for i in pos for j in neg)/(len(pos)*len(neg))
   assert abs(pairwise-c['scores'][split]['A']['rawScore'])<1e-12;tested+=1
 js(p/'rescore-checks.json',{'candidate_files_verified':tested,'all_artifact_hashes_match':True,'strict_hard_predictions_only':True,'independent_pairwise_auc_and_sklearn_agree':True,'same_labels_rows_for_both_rules':True,'models_refit':False});print('Saved-output cross-scoring QC passed:',tested,'files')
if __name__=='__main__':main()
