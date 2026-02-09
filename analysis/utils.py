# analysis/utils.py

def patch16_to_patch26(patch16: str):
    """
    '16.2' -> '26.2' (표시용)
    """
    if not isinstance(patch16, str):
        return None
    if "." not in patch16:
        return patch16
    major, minor = patch16.split(".", 1)
    if major == "16":
        return f"26.{minor}"
    return patch16


def is_season_26(patch16: str) -> bool:
    """
    '16.x' 패치는 26시즌으로 간주
    """
    if not isinstance(patch16, str):
        return False
    return patch16.startswith("16.")
