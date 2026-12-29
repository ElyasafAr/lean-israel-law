"""Curated public pilot. No model, archive credentials or discovery database on the host."""
import json
from pathlib import Path
from . import ROOT, auto_chain, auto_read, automatic, layers, opinions, rolling, ruling_ai

# These labels describe the pilot's synthetic findings, not verbatim quotations.
OPERATIONS = {
    "keep": ("keep", ""),
    "knowledge": ("exclude", "הרוכש השני ידע על העסקה הראשונה"),
    "inquiry": ("require", "הרוכש השני ערך בירור סביר"),
    "estoppel": ("separate", "היה מצג ויתור שניתן לייחס לעירייה והרוכשים הסתמכו עליו באופן סביר ושינו את מצבם לרעה"),
}


def prepare(service):
    info,draft = layers.read(service,opinions.KEY)
    context = auto_read.context(info,auto_read.GANTZ)
    items = []
    for row in json.loads((ROOT/"case_law/gantz-series.json").read_text()):
        effect,condition = OPERATIONS[row["step"]]
        plan = dict(effect=effect,condition=condition,
                    result="בחינת השתק" if effect=="separate" else "")
        items.append(dict(id=rolling.digest([info["draft"],row]),case='ע"א '+row["case"],
                          court="בית המשפט העליון",date=row["date"],plan=plan,
                          title=row["title"],pin=row["pin"],reading=row["reading"],focus=row["focus"]))
    run = auto_chain.verify(service,info,draft,auto_read.GANTZ,automatic.plans(items,{}))
    digest = rolling.digest([items,context,info,run["program"],Path(__file__).read_text()])
    return info,draft,context,items,digest,run


def correction(data):
    """Take the explicit effect from the form. No submitted text enters executable code."""
    if not isinstance(data,dict) or set(data)!={"effect","condition","result"}:
        raise ruling_ai.Clarify("Choose an effect")
    op = data["effect"]
    if op not in ("keep","require","exclude","separate"):
        raise ruling_ai.Clarify("Unknown effect")
    condition = opinions.clean(data,"condition",600,op!="keep")
    result = opinions.clean(data,"result",600,op=="separate")
    return dict(effect=op,condition=condition if op!="keep" else "",
                result=result if op=="separate" else "")
