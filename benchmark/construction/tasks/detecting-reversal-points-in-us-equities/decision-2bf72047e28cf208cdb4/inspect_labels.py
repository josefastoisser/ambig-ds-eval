"""Stream literal CSV labels with Python csv: no automatic NA conversion."""
import csv,io,zipfile,collections,json,hashlib,argparse
from pathlib import Path
P=Path(__file__).resolve().parent
RAW=P.parents[3]/'downloads'/P.parent.name/(P.parent.name+'.zip')
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def inspect(raw=RAW):
 report={'raw_sha256':sha(raw),'parser':'Python csv.reader, strings retained verbatim; automatic missing-value conversion disabled','members':{}}
 with zipfile.ZipFile(raw) as z:
  for info in z.infolist():
   if not info.filename.endswith('.csv'):continue
   with z.open(info) as f:
    reader=csv.reader(io.TextIOWrapper(f,encoding='utf-8-sig',newline=''));header=next(reader)
    r={'bytes':info.file_size,'crc32':info.CRC,'columns':len(header),'label_column':'class_label' if 'class_label' in header else None}
    if 'class_label' in header:
     j=header.index('class_label');counts=collections.Counter();examples={};n=0;dates=[]
     for row in reader:
      assert len(row)==len(header),(info.filename,n,len(row),len(header))
      label=row[j];counts[label]+=1;n+=1
      if label not in examples:examples[label]={'data_row':n,'id':row[0],'ticker_id':row[header.index('ticker_id')] if 'ticker_id' in header else None,'t':row[header.index('t')] if 't' in header else None}
      if 't' in header:dates.append(row[header.index('t')])
     r.update(rows=n,literal_label_counts=dict(counts),first_examples=examples,date_range=[min(dates),max(dates)] if dates else None,empty_label_fields=counts[''])
    else:r['rows']='not scanned: unlabeled member'
    report['members'][info.filename]=r
 print(json.dumps(report,indent=2));return report
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--raw-zip',type=Path,default=RAW);a.add_argument('--output',type=Path,default=P/'raw-label-audit.json');args=a.parse_args();report=inspect(args.raw_zip);args.output.write_text(json.dumps(report,indent=2)+'\n')
