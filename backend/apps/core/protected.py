"""Readable messages when a delete is blocked by records that must be kept (on_delete=PROTECT)."""
from collections import Counter


def describe_protected(protected_objects) -> str:
    """e.g. "2 student certificates and 1 admission document"."""
    counts = Counter(type(obj)._meta for obj in protected_objects)
    parts = [
        f"{count} {meta.verbose_name if count == 1 else meta.verbose_name_plural}"
        for meta, count in counts.most_common()
    ]
    if not parts:
        return "other records"
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def protected_delete_message(protected_objects, subject: str = "This record") -> str:
    return (
        f"{subject} can't be deleted because it is linked to {describe_protected(protected_objects)}. "
        "These are official records and must be kept."
    )
