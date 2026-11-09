from grader import grade
import argparse,json
a=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,'B'),allow_nan=False))
