import zipfile,xml.etree.ElementTree as E
import pandas as pd
ALLOWLIST=['age','race','earnwke','married','union','ne_states','so_states','ce_states','we_states','government','private','self','educ_lths','educ_hs','educ_somecol','educ_aa','educ_bac','educ_adv','female']
def read_workbook(path):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
 with zipfile.ZipFile(path) as z:
  ss=[''.join(n.itertext()) for n in E.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',ns)] if 'xl/sharedStrings.xml' in z.namelist() else []
  rows=E.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:row',ns);out=[]
  for r in rows:
   vals=['']*21
   for c in r:
    ref=c.attrib['r'];letters=''.join(x for x in ref if x.isalpha());idx=0
    for x in letters:idx=idx*26+ord(x)-64
    v=c.find('m:v',ns);text=v.text if v is not None else ''
    vals[idx-1]=ss[int(text)] if c.attrib.get('t')=='s' else text
   out.append(vals)
 return pd.DataFrame(out[1:],columns=out[0])
