"""
    .. module:: redaction
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Argv secret-marking and redaction helpers for the VMware
                   Workstation interop client.

    The ``vmrun`` guest-exec subcommands accept the guest password on the
    command line via the ``-gp`` flag (and an encrypted VM's password via
    ``-vp``). The real argv must carry the plaintext password so the command
    can actually execute, but any copy of that argv that is stored on a
    result object, embedded in an exception, or written to a log must have
    the secret scrubbed.

    The value after a secret flag is passed to the runner as a
    :class:`ccai.interfaces.icommandrunner.SecretArg`, so a runner that
    declares ``secret_args`` redacts it in its own log lines. A runner that
    does not know the type runs it as a plain ``str`` and may log it.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import List, Optional

from ccai.interfaces.icommandrunner import SecretArg
from ccai.interfaces.icommandrunner import redact_argv as _foundations_redact_argv


_REDACTED_PLACEHOLDER = "<redacted>"
_SECRET_FLAGS = ("-gp", "-vp")


def mark_secret_argv(*, argv: List[str]) -> List[str]:
    """
        Return a copy of ``argv`` in which the value following any secret
        flag (``-gp``, the guest password; ``-vp``, the VM encryption
        password) is a :class:`SecretArg`.

        A ``SecretArg`` compares, hashes and runs exactly like its ``str``
        value, so the command is unchanged; only its logging changes.
        Elements that already are ``SecretArg`` are kept as they are.

        :param argv: The argv to mark.

        :returns: A marked copy of ``argv``; the input is never mutated.
    """
    marked: List[str] = []
    mark_next = False
    for token in argv:
        if mark_next is True:
            if isinstance(token, SecretArg):
                marked.append(token)
            else:
                marked.append(SecretArg(token))
            mark_next = False
            continue

        marked.append(token)
        if token in _SECRET_FLAGS:
            mark_next = True

    rtnval = marked
    return rtnval


def redact_argv(*, argv: Optional[List[str]]) -> Optional[List[str]]:
    """
        Return a copy of ``argv`` that is safe for a log line, a result
        object or an exception message: every
        :class:`SecretArg` element, and the value following any secret flag
        (``-gp``, ``-vp``), is replaced by a redaction placeholder.

        The original list is never mutated; the real argv used for dispatch
        is left intact.

        :param argv: The argv to redact, or ``None``.

        :returns: A redacted copy of ``argv`` (plain ``str`` elements only),
            or ``None`` when ``argv`` is ``None``.
    """
    if argv is None:
        rtnval: Optional[List[str]] = None
        return rtnval

    unmarked = _foundations_redact_argv(argv, placeholder=_REDACTED_PLACEHOLDER)

    redacted: List[str] = []
    redact_next = False
    for token in unmarked:
        if redact_next is True:
            redacted.append(_REDACTED_PLACEHOLDER)
            redact_next = False
            continue

        redacted.append(token)
        if token in _SECRET_FLAGS:
            redact_next = True

    rtnval = redacted
    return rtnval


__all__ = ["mark_secret_argv", "redact_argv"]
