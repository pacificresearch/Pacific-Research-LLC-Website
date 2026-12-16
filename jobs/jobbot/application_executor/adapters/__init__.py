from . import ashby, avature, greenhouse, lever, oracle, workday

_REG = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "workday": workday, "oracle": oracle, "avature": avature}


def get(kind: str):
    return _REG[kind]
