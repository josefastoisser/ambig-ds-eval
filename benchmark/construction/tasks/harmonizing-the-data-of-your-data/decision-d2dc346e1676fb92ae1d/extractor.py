"""Source-span age candidates; no access to study references or reference perturbations."""
import math
import re
from age_parser import parse_age

N = r'\d+(?:\.\d+)?'
U = r'(?:years?|months?|weeks?|days?|[YMWD])'
RANGE = re.compile(r'(?<![\w.])('+N+r')\s*('+U+r')?\s*(?:-|–|—|\bto\b)\s*('+N+r')\s*('+U+r')(?![a-zA-Z])',re.I)
LONG = re.compile(r'(?<![\w.])'+N+r'\s*[-–]?\s*(?:years?|months?|weeks?|days?)(?![a-zA-Z])',re.I)
COMPACT = re.compile(r'(?<![\w.])(?:'+N+r'\s*[YMWD])(?:\s*'+N+r'\s*[YMWD])*(?![a-zA-Z0-9])')
BARE = re.compile(r'\b(?:age(?:d|s)?)(?:\s+(?:of|at death))?\s*[:=(]?\s*('+N+r')(?![\d.])',re.I)
LIST = re.compile(r'\b(?:aged|ages?)\s*[:=(]?\s*('+N+r'(?:\s*(?:,|;|and|&)\s*'+N+r'){1,19})\s*('+U+r')(?![a-zA-Z])',re.I)
AGE = re.compile(r'\b(?:age|aged|ages|old|elderly|newborn|postnatal|gestational)\b',re.I)
PERSON = re.compile(r'\b(?:patient|patients|donor|donors|subjects?|volunteers?|cohort|individuals?|male|female|children|human|mice|mouse|rats?|infants?)\b',re.I)
PROCEDURE = re.compile(r'\b(?:incubat\w*|treat\w*|cultu\w*|centrifug\w*|stored|storage|cultivat\w*|washed|digested|passage|concentration)\b',re.I)
SECTIONS=['TITLE','ABSTRACT','INTRO','RESULTS','DISCUSS','FIG','METHODS']


def candidates(publication):
    output=[]
    def add(value,section,start,end,text,kind):
        try:key=parse_age(value)
        except ValueError:return
        if key is None:return
        context=text[max(0,start-100):min(len(text),end+100)]
        near=text[max(0,start-40):min(len(text),end+40)]
        aged=bool(AGE.search(near));person=bool(PERSON.search(context));procedure=bool(PROCEDURE.search(near))
        upper=float(min(key[2],1000000)) if key[0]=='interval' else 0.
        features=[float(aged),float(person),float(procedure),float('old' in near.casefold()),
                  float(key[0]=='interval'),float(key[0]=='interval' and key[1]!=key[2]),
                  math.log1p(upper),float(kind=='compact'),float(kind=='bare'),float(kind=='endpoint'),
                  *[float(section==s) for s in SECTIONS]]
        output.append(dict(value=value,key=key,section=section,start=start,end=end,kind=kind,
                           age_context=aged,person_context=person,procedure_context=procedure,
                           features=features,context=context,literal_score=2*aged+person-procedure+int('old' in near.casefold())))
    for section in SECTIONS:
        text=publication.get(section,'')
        if not isinstance(text,str):continue
        ranges=[]
        for m in RANGE.finditer(text):
            ranges.append((m.start(),m.end()))
            unit1=m[2] or m[4];unit2=m[4]
            value=m[1]+unit1+'-'+m[3]+unit2
            add(value,section,m.start(),m.end(),text,'range')
            add(m[1]+unit1,section,m.start(),m.end(),text,'endpoint')
            add(m[3]+unit2,section,m.start(),m.end(),text,'endpoint')
        for pattern,kind in [(LONG,'literal'),(COMPACT,'compact')]:
            for m in pattern.finditer(text):
                if any(a<=m.start() and m.end()<=b for a,b in ranges):continue
                value=re.sub(r'(?<=\d)\s*[-–]\s*(?=[A-Za-z])','',m[0])
                add(value,section,m.start(),m.end(),text,kind)
        for m in LIST.finditer(text):
            for number in re.findall(N,m[1]):add(number+m[2],section,m.start(),m.end(),text,'listed')
        for m in BARE.finditer(text):
            following=text[m.end():m.end()+25]
            if re.match(r'\s*[-–]?\s*'+U+r'(?![A-Za-z])',following,re.I) or re.match(r'\s*(?:-|–|to)\s*'+N,following,re.I):continue
            add(m[1],section,m.start(1),m.end(1),text,'bare')
    return output


def deduplicate(records,scores,threshold=0.,top=None,ranges='keep'):
    ranked=sorted(zip(records,scores),key=lambda x:(-float(x[1]),x[0]['section'],x[0]['start'],x[0]['value']))
    seen={}
    for record,score in ranked:
        if score<threshold:continue
        if ranges=='keep' and record['kind']=='endpoint':continue
        if ranges=='endpoints' and record['kind']=='range':continue
        seen.setdefault(record['key'],record['value'])
        if top is not None and len(seen)>=top:break
    return list(seen.values())
