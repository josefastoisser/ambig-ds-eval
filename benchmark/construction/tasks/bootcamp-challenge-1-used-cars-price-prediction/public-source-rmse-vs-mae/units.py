"""Stateless feature-unit parsing; no fitted statistics and no use of Price."""
import math,re
NUM=['Year','Kilometers_Driven','Seats','Mileage_kmpl','Mileage_km_per_kg','Engine_cc','Power_bhp','New_Price_lakh']
CAT=['Name','Brand','Location','Fuel_Type','Transmission','Owner_Type']
def norm(x):return ' '.join(str(x).casefold().split())
def number(x):
 s=str(x).strip()
 if s.casefold() in ['', 'na','nan','null','none']:return math.nan
 v=float(s);assert math.isfinite(v) and v>=0, 'Invalid numeric feature';return v

def unit(x,allowed):
 s=str(x).strip()
 if s.casefold() in ['', 'na','nan','null','none']:return math.nan,None
 m=re.fullmatch(r'(null|[0-9]+(?:\.[0-9]+)?)\s+(.+)',s,re.I);assert m, f'Unrecognized unit value: {s}'
 u=norm(m[2]);assert u in allowed, f'Unexpected unit: {u}'
 return number(m[1]),u

def features(row):
 d={k:norm(row.get(k,'')) for k in CAT if k!='Brand'};d['Brand']=norm(row['Name']).split()[0]
 for k in ['Year','Kilometers_Driven','Seats']:d[k]=number(row.get(k,''))
 v,u=unit(row.get('Mileage',''),['kmpl','km/kg']);d['Mileage_kmpl']=v if u=='kmpl' else math.nan;d['Mileage_km_per_kg']=v if u=='km/kg' else math.nan
 d['Engine_cc']=unit(row.get('Engine',''),['cc'])[0];d['Power_bhp']=unit(row.get('Power',''),['bhp'])[0]
 v,u=unit(row.get('New_Price',''),['lakh','cr']);d['New_Price_lakh']=v*100 if u=='cr' else v
 return d
