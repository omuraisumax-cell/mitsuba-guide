"""Per-request medical calculation trace; nothing is written to disk or shared."""
from copy import deepcopy
from . import dialog
from .rules import evaluate

def _inputs(q, chosen, history):
    topic,year,facts,_,conflict=dialog.context(q,chosen,history)
    if topic!="medical":
        return None
    # Show only confirmed calculation inputs, never names or raw conversation.
    values={"tax_year":year if not conflict else None,"total_income_yen":facts.get("total_income_yen")}
    group=facts.get("expenses")
    values["expenses"]=deepcopy(group) if isinstance(group,list) else None
    return values

def attach(q,year,history,result):
    if result.get("reason") in {"privacy","nonpublic_records","external_action"}:
        return result
    current=_inputs(q,year,history)
    if current is None:
        return result
    events=[]
    before=None
    # User-supplied input only. Past values are recalculated for display, never
    # passed as answers to the current turn or used as calculator inputs.
    for i,msg in enumerate(history+[q]):
        newest=i==len(history)
        view=current if newest else _inputs(msg,None,history[:i])
        if view is None:
            continue
        if before==view and not newest:
            continue
        if newest:
            decision=result
        else:
            decision=dialog.decide(msg,None,history[:i],evaluate) or {}
        amount=decision.get("rule_values",{}).get("deduction_yen")
        changes=[{"field":k,"before":deepcopy(before[k]),"after":deepcopy(v)}
                 for k,v in view.items() if before is not None and before[k]!=v]
        event={"turn":i+1,"input":view,"changes":changes,
               "status":decision.get("decision","ABSTAIN"),"current":newest}
        if type(amount) is int and decision.get("decision") in ("ANSWER","CONDITIONAL"):
            event["deduction_yen"]=amount
        if newest or changes or before is None:
            events.append(event)
        before=view
    return result|{"calculation_trace":{"topic":"medical","history_is_transient":True,
                   "previous_results_are_reference_only":True,"events":events}}
