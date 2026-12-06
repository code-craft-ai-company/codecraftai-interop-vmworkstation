"""
    .. module:: guestcredential
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Guest credential carrier for ``vmrun`` guest-exec verbs.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from dataclasses import dataclass, field


@dataclass
class GuestCredential:
    """
        Username/password pair passed to ``vmrun -gu/-gp`` for guest-exec
        verbs (``runProgramInGuest``, ``copyFileFromHostToGuest``,
        ``copyFileFromGuestToHost``).

        The password is left out of ``repr()`` / ``str()``, so logging or
        printing a credential (or an object that holds one) does not show
        it.

        ``vmrun`` only accepts the guest password as the command-line
        argument after ``-gp``. While a guest-exec verb runs, the password
        is therefore visible in the process list of the host that runs
        ``vmrun``. The client passes it to the ``ICommandRunner`` as a
        :class:`ccai.interfaces.icommandrunner.SecretArg`: a runner that
        declares ``secret_args`` keeps it out of its command logs, while a
        runner that does not declare it may still log it. The argv copies
        this package stores on results and exceptions are always redacted
        (see :func:`ccai.interop.vmworkstation.redaction.redact_argv`).

        :param username: Guest OS username.
        :param password: Guest OS password.
    """
    username: str
    password: str = field(repr=False)


__all__ = ["GuestCredential"]
