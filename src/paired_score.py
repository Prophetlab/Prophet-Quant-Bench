"""Signed matched-benchmark scores in the economic units fixed before the cohort."""
import math

def components(result, policy):
    if type(result.get('valid')) is not bool:
        raise ValueError('Missing validity field')
    if not result['valid']:
        return []
    rows=result.get('factors') or [result]
    if len(rows)!=policy['answer_count']:
        raise ValueError('Unexpected answer count')
    return rows

def grade(policy, result, control):
    rows=components(result,policy)
    metrics=policy['metrics']
    if not math.isclose(math.fsum(v['weight'] for v in metrics),1.0) or len({v['key'] for v in metrics})!=len(metrics):
        raise ValueError('Invalid frozen metric configuration')
    if not rows or any(not r.get('valid',False) or r.get('eligible') is False for r in rows):
        return {'valid':False,'value':0.,'quantitative':None,'terms':[],'reason':'invalid submission','failure':result.get('failure',{})}
    terms=[]; deductions=[]
    for row in rows:
        pair=row.get('matched_control_metrics',control['metrics'])
        scores={}
        for m in metrics:
            key=m['key']; x=row['metrics'][key]; b=pair[key]; unit=m['unit']
            if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (x,b,unit,m['weight'])) or unit<=0 or m['direction'] not in [-1,1] or m['weight']<0:
                raise ValueError('Invalid measured term '+key)
            difference=x-b
            if m.get('transform')=='relative_to_control':
                if b<=1e-12:raise ValueError('Nonpositive matched loss for '+key)
                difference/=b
            if m.get('penalty_excess_only'):difference=max(difference,0.)
            scores[key]=m['direction']*m['weight']*difference/unit
        terms.append(scores)
        sev=row['consistency_severity'];base=control['severity']
        if not all(math.isfinite(v) and 0<=v<=1 for v in [sev,base]):raise ValueError('Malformed adjudication')
        deductions.append(policy['max_raw_deduction']*(sev-base))
    q=math.fsum(math.fsum(t.values()) for t in terms)/len(rows)
    deduction=math.fsum(deductions)/len(rows)
    return {'valid':True,'value':q-deduction,'quantitative':q,'net_judge_deduction':deduction,'terms':terms}
