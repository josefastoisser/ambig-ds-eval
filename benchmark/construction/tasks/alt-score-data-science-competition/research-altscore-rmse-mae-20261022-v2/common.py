import csv,hashlib,json,pathlib,shutil,subprocess,sys
HERE=pathlib.Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
REPO=V3.parent
GROUP=HERE.name
def sha(p):
 h=hashlib.sha256()
 with pathlib.Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_text())
def save(p,x):
 p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
def rows(p):
 with pathlib.Path(p).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def csvout(p,cols,data):
 with pathlib.Path(p).open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(data)
def clone(src,dst):
 src=pathlib.Path(src);dst=pathlib.Path(dst)
 if dst.exists() or dst.is_symlink():raise ValueError('Refusing conflicting copy')
 if sys.platform=='darwin':subprocess.run(['/bin/cp','-c',str(src),str(dst)],check=True)
 else:shutil.copyfile(src,dst)
 assert src.stat().st_ino!=dst.stat().st_ino and not dst.is_symlink()
def inventory(root):return {str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(root.rglob('*')) if p.is_file()}
def parent(cell,res):
 x=int(cell,16);r=(x>>52)&15
 if x>>59&15!=1 or r!=8 or not 0<=res<=8:raise ValueError('Invalid resolution8 cell')
 return format((x&~(15<<52))|(res<<52)|((1<<(3*(15-res)))-1),'x')
def digits(cell):
 x=int(cell,16)
 if parent(cell,8)!=cell or any((x>>(3*(15-r)))&7>6 for r in range(1,9)):raise ValueError('Invalid H3 digits')
 return [(x>>45)&127]+[(x>>(3*(15-r)))&7 for r in range(1,9)]
