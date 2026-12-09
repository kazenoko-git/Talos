"""Shared KiCad 9 S-expression helpers and validators."""

import uuid


def stable_uuid(seed: str) -> str:
    """Return a deterministic UUIDv5 string from a human-readable seed."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"talos2b-carrier/{seed}"))


def check_balanced_sexpr(text: str, filename: str) -> None:
    """Verify balanced parentheses outside quoted strings."""
    depth = 0
    in_str = False
    escape = False
    for idx, ch in enumerate(text):
        if escape:
            escape = False
            continue
        if in_str:
            if ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ValueError(f"{filename}: unexpected ')' at offset {idx}")
    if in_str:
        raise ValueError(f"{filename}: unterminated string literal")
    if depth != 0:
        raise ValueError(f"{filename}: unbalanced parentheses (depth={depth})")


def net_declarations(nets: list[str]) -> str:
    """Format KiCad 9 top-level net declarations."""
    lines = ['\t(net 0 "")']
    for idx, name in enumerate(nets, start=1):
        lines.append(f'\t(net {idx} "{name}")')
    return "\n".join(lines)
