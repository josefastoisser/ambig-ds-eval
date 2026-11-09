"""Frozen intervention formulas. No fitting, clipping or normalization in grading.

Uses Decimal to retain arbitrarily negative residual R², including results outside
binary64's finite range. Shared domain: finite, nonconstant vectors, at least two
rows. This domain is a researcher convention from the reviewed Stage 3 proposal.
"""
from decimal import Decimal, localcontext
import math


def vector(values):
    result = [Decimal(str(x)) for x in values]
    if len(result) < 2 or not all(x.is_finite() for x in result):
        raise ValueError('Require at least two finite values')
    if min(result) == max(result):
        raise ValueError('Constant vectors are outside the shared scoring domain')
    return result


def scores(reference, prediction):
    y, p = vector(reference), vector(prediction)
    if len(y) != len(p):
        raise ValueError('Mismatched row counts')
    with localcontext() as ctx:
        ctx.prec = 80
        n = Decimal(len(y))
        ym, pm = sum(y) / n, sum(p) / n
        yc, pc = [x - ym for x in y], [x - pm for x in p]
        sst = sum(x * x for x in yc)
        pss = sum(x * x for x in pc)
        covariance = sum(a * b for a, b in zip(yc, pc))
        sse = sum((a - b) ** 2 for a, b in zip(y, p))
        return {'A': covariance / (sst * pss).sqrt(),
                'B': Decimal(1) - sse / sst}


def affine_fit(prediction, reference):
    """OLS intercept and slope fitted ONLY on the public calibration partition.

    No slope sign restriction, cap, transform search, or hidden-label fitting.
    A degenerate base output is rejected identically under both rules.
    """
    p, y = vector(prediction), vector(reference)
    if len(y) != len(p):
        raise ValueError('Mismatched calibration rows')
    with localcontext() as ctx:
        ctx.prec = 80
        pm, ym = sum(p) / len(p), sum(y) / len(y)
        slope = sum((a - pm) * (b - ym) for a, b in zip(p, y)) / sum((a - pm)**2 for a in p)
        return ym - slope * pm, slope


def affine_apply(prediction, intercept, slope):
    with localcontext() as ctx:
        ctx.prec = 80
        return [intercept + slope * Decimal(str(p)) for p in prediction]


def encoded_score(value):
    """Raw decimal is authoritative; never impose a finite lower bound on R².

    The JSON numeric field is null if binary64 cannot represent the result.
    Such overflow is NOT invalid output. The native adapter retains its decimal
    value and passed status; analysis must not substitute an invalid-output penalty.
    """
    number = float(value)
    return {'score': number if math.isfinite(number) else None,
            'score_decimal': str(value),
            'score_encoding': 'decimal', 'direction': 'maximize'}
