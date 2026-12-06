from __future__ import annotations

from collections.abc import Iterable


def sort_ids(ids: Iterable[str], order: list[str], pinned: set[str]) -> list[str]:
    """Épinglés d'abord, puis l'ordre sauvegardé ; les modules inconnus passent à la fin."""
    position = {module_id: i for i, module_id in enumerate(order)}
    return sorted(
        ids,
        key=lambda module_id: (module_id not in pinned, position.get(module_id, len(position)), module_id),
    )


def normalize(displayed: list[str], pinned: set[str]) -> list[str]:
    """Garde l'ordre relatif, mais remonte les épinglés."""
    return [i for i in displayed if i in pinned] + [i for i in displayed if i not in pinned]


def move_id(ids: list[str], module_id: str, delta: int, pinned: set[str]) -> list[str]:
    """Déplace un module de `delta` crans dans son groupe (épinglés ou autres)."""
    is_pinned = module_id in pinned
    group = [i for i in ids if (i in pinned) == is_pinned]
    index = group.index(module_id)
    target = index + delta
    if not 0 <= target < len(group):
        return list(ids)
    group[index], group[target] = group[target], group[index]
    pinned_part = group if is_pinned else [i for i in ids if i in pinned]
    others = [i for i in ids if i not in pinned] if is_pinned else group
    return pinned_part + others