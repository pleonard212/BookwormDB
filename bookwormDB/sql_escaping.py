"""
Utilities for safely embedding literal values into raw SQL text.

Historically this codebase relied on `MySQLdb.escape_string`, a
connection-less escaping helper. That top-level function was removed
in modern mysqlclient (2.2+) because escaping without a connection's
charset context can silently be unsafe -- the driver now only exposes
escaping as a method on a live connection (`conn.escape_string(...)`).

Rather than depend on private/removed driver internals (or require
threading a live connection into every string-building helper), we
implement the standard MySQL/MariaDB string-literal escaping rules
ourselves. This is stable across driver versions and needs no
connection.

NOTE: where possible, new/refactored code should prefer parameterized
queries (`cursor.execute(sql, params)`) instead of interpolating
escaped values into SQL text -- that's the real modern best practice.
This module exists to support the legacy query-builder
(`where_from_hash` and friends) that still assembles raw SQL strings
by concatenation before a single execute() call.
"""

_ESCAPE_MAP = {
    "\x00": "\\0",
    "\n": "\\n",
    "\r": "\\r",
    "\\": "\\\\",
    "'": "\\'",
    '"': '\\"',
    "\x1a": "\\Z",
}


def escape_string(value):
    """
    Escape a value for safe inclusion inside a single- or
    double-quoted MySQL/MariaDB string literal (assumes the default
    sql_mode, i.e. NO_BACKSLASH_ESCAPES is *not* set -- true for
    stock MariaDB 12.3 unless you've changed it).

    Mirrors the behavior of the now-removed `MySQLdb.escape_string`
    top-level function, but works regardless of installed driver
    version and requires no live connection.
    """
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    else:
        value = str(value)
    return "".join(_ESCAPE_MAP.get(char, char) for char in value)