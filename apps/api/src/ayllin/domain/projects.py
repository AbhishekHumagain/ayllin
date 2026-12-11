"""Names for generated .NET solutions are validated before any template IO."""

import re

from ayllin.domain.errors import ApplicationError

RESERVED = {
    "static",
    "class",
    "namespace",
    "public",
    "private",
    "internal",
    "protected",
    "void",
    "int",
    "string",
    "object",
    "new",
    "base",
    "this",
    "event",
    "default",
    "using",
    "return",
    "var",
    "dynamic",
    "record",
    "required",
    "file",
    "global",
    "system",
    "microsoft",
    "con",
    "prn",
    "aux",
    "nul",
}


def project_name(value: str) -> str:
    name = value.strip()
    if (
        not re.fullmatch(r"[A-Z][A-Za-z0-9]{1,49}", name)
        or name.lower() in RESERVED
        or re.fullmatch(r"(?:COM|LPT)[0-9]", name, re.I)
    ):
        raise ApplicationError(
            "Use 2-50 letters or digits, starting with an uppercase letter, such as MyProject. "
            "Spaces, punctuation and reserved names are not supported.",
            400,
        )
    return name
