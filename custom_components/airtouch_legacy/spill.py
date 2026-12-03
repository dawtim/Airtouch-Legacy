"""Supplementary damper allocation, not measured airflow or safety interlock."""
import json
import math


def parse_groups(raw):
    groups = json.loads(raw)
    if not isinstance(groups, list):
        raise ValueError('Expected a list of systems')
    used = set()
    for g in groups:
        weights = g['weights']
        if not isinstance(weights, dict) or not weights:
            raise ValueError('Weights required')
        zones = {int(k) for k in weights}
        if any(str(int(k)) != k for k in weights) or not zones <= set(range(1, 7)) or used & zones:
            raise ValueError('Invalid or overlapping zones')
        used |= zones
        if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in weights.values()):
            raise ValueError('Invalid weights')
        target = g['minimum']
        if type(target) not in (int,float) or not math.isfinite(target) or not 0 < target <= sum(weights.values()):
            raise ValueError('Invalid minimum')
        spill = g['spill']
        if not isinstance(spill,list) or not spill or any(type(z) is not int or z not in zones for z in spill) or len(set(spill)) != len(spill):
            raise ValueError('Invalid spill list')
    return groups


def allocate(requested, groups):
    result = list(requested)
    for g in groups:
        weights = g['weights']
        def total():
            return sum(w * result[int(z)-1] / 100 for z,w in weights.items())
        for z in g['spill']:
            while total() + 1e-9 < g['minimum'] and result[z-1] < 100:
                result[z-1] += 10
        if total() + 1e-9 < g['minimum']:
            raise ValueError('Insufficient configured spill capacity')
    return result
