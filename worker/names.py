import re


def split_name(name):
    m = re.match(r"^(.*?)\s*(\([^)]*\))?$", name.strip())
    return m.group(1), m.group(2) or ""


def display_name(label, title=None):
    base, suffix = split_name(label)
    if title:
        base = split_name(title)[0]
    return f"{base} {suffix}".strip()
