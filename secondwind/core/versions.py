"""Names of released versions: v1.2.3, v1.2.3-rc1."""

import re

_VERSION = re.compile(r"^v\d{1,4}\.\d{1,4}\.\d{1,4}(-[0-9A-Za-z.]{1,20})?$")


def valid_version(name: object) -> bool:
    return isinstance(name, str) and bool(_VERSION.fullmatch(name))
