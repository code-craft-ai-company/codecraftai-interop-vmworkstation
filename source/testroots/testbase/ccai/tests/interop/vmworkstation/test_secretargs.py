"""
    W11-F3: secret ``vmrun`` argv elements (the guest password after
    ``-gp``, a VM encryption password after ``-vp``) reach the runner as
    :class:`SecretArg` whose ``str`` value is the real password, with no
    capability check, and never show in this package's own logs, results or
    error text.
"""


import logging

from typing import List, Optional

from ccai.interfaces.icommandrunner import (
    RunnerCapabilities,
    RunResult,
    SecretArg,
)
from ccai.interfaces.icommandrunner import redact_argv as foundations_redact_argv

from ccai.interop.vmworkstation import (
    AspectsVMWorkstation,
    GuestCredential,
    VMRunCommandError,
    VMWorkstationActionStatus,
    VMWorkstationClient,
    redact_argv,
)
from ccai.interop.vmworkstation.redaction import mark_secret_argv
from ccai.interop.vmworkstation.vmrundispatcher import VMRunDispatcher

from .mockcommandrunner import (
    MockCommandRunner,
)

from ccai import testbase


_VMX = "/vms/u.vmx"
_SECRET = "sup3r-s3cr3t-pw"
_VM_SECRET = "vm-encrypti0n-pw"
_RUNNER_LOGGER_NAME = "test.vmworkstation.fakerunner"


class _LoggingRunner(MockCommandRunner):
    """
        A fake runner that logs each command line the way the suite's
        runners do: redacted when it declares ``secret_args``, plain
        otherwise.
    """

    def __init__(
        self,
        *,
        secret_args: bool,
        default: Optional[RunResult] = None,
    ) -> None:
        super().__init__(default=default)
        self._secret_args = secret_args
        return

    @property
    def capabilities(self) -> RunnerCapabilities:
        rtnval = RunnerCapabilities(secret_args=self._secret_args)
        return rtnval

    def run(self, args: List[str], **kwargs) -> RunResult:
        if self._secret_args is True:
            shown = foundations_redact_argv(args)
        else:
            shown = list(args)
        logging.getLogger(_RUNNER_LOGGER_NAME).info(
            "RUNNING: %s", " ".join(shown),
        )
        rtnval = super().run(args, **kwargs)
        return rtnval


class _CapturingHandler(logging.Handler):
    """
        Collects every formatted record, with its logger name.
    """

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: List[logging.LogRecord] = []
        return

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)
        return

    def lines(self, *, runner: bool) -> List[str]:
        rtnval = [
            "{} {} {!r}".format(rec.name, rec.getMessage(), rec.args)
            for rec in self.records
            if (rec.name == _RUNNER_LOGGER_NAME) is runner
        ]
        return rtnval


def _capture() -> _CapturingHandler:
    handler = _CapturingHandler()
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    return handler


def _release(handler: _CapturingHandler) -> None:
    logging.getLogger().removeHandler(handler)
    return


def _cred() -> GuestCredential:
    return GuestCredential(username="u", password=_SECRET)


def _ok() -> RunResult:
    return RunResult(exit_code=0, stdout="", stderr="")


def _fail() -> RunResult:
    return RunResult(exit_code=2, stdout="", stderr="guest-error")


def _assert_secret_arg_at_gp(argv: List[str]) -> None:
    gp_index = argv.index("-gp")
    value = argv[gp_index + 1]
    assert isinstance(value, SecretArg)
    assert str(value) == _SECRET
    assert value == _SECRET
    assert _SECRET not in repr(value)
    for idx, token in enumerate(argv):
        if idx != gp_index + 1:
            assert not isinstance(token, SecretArg)


def _guest_calls(client: VMWorkstationClient) -> None:
    client.run_program_in_guest(
        vmx_path=_VMX, guest_credential=_cred(), program="/bin/true",
    )
    client.copy_file_to_guest(
        vmx_path=_VMX, guest_credential=_cred(), source="/h", target="/g",
    )
    client.copy_file_from_guest(
        vmx_path=_VMX, guest_credential=_cred(), source="/g", target="/h",
    )
    return


def test_runner_receives_secret_arg_for_every_guest_verb() -> None:
    runner = MockCommandRunner(default=_ok())
    client = VMWorkstationClient(runner=runner)

    _guest_calls(client)

    assert len(runner.calls) == 3
    for argv, _kwargs in runner.calls:
        _assert_secret_arg_at_gp(argv)


def test_secret_arg_needs_no_capability_and_still_runs() -> None:
    """
        A runner that declares nothing gets the same SecretArg and its
        seeded plain-str argv still matches, so the command runs unchanged.
    """
    dispatched = [
        "vmrun", "-T", "ws",
        "-gu", "u", "-gp", _SECRET,
        "runProgramInGuest", _VMX,
        "/bin/true",
    ]
    runner = MockCommandRunner()
    runner.seed(argv=dispatched, result=_ok())
    client = VMWorkstationClient(runner=runner)

    result = client.run_program_in_guest(
        vmx_path=_VMX, guest_credential=_cred(), program="/bin/true",
    )

    assert result.status == VMWorkstationActionStatus.SUCCESS
    assert runner.calls[0][0] == dispatched
    _assert_secret_arg_at_gp(runner.calls[0][0])


def test_secret_aware_runner_logs_never_show_password() -> None:
    runner = _LoggingRunner(secret_args=True, default=_ok())
    client = VMWorkstationClient(runner=runner)

    handler = _capture()
    try:
        _guest_calls(client)
    finally:
        _release(handler)

    runner_lines = handler.lines(runner=True)
    assert len(runner_lines) == 3
    for line in runner_lines:
        assert _SECRET not in line
        assert "-gp ***" in line


def test_plain_runner_still_gets_the_real_password() -> None:
    """
        A runner that does not declare secret_args just runs the value:
        this documents the remaining exposure, which is the runner's own.
    """
    runner = _LoggingRunner(secret_args=False, default=_ok())
    client = VMWorkstationClient(runner=runner)

    handler = _capture()
    try:
        client.run_program_in_guest(
            vmx_path=_VMX, guest_credential=_cred(), program="/bin/true",
        )
    finally:
        _release(handler)

    _assert_secret_arg_at_gp(runner.calls[0][0])
    assert _SECRET in handler.lines(runner=True)[0]


def test_package_logs_results_and_errors_never_show_password() -> None:
    runner = _LoggingRunner(secret_args=False, default=_fail())
    client = VMWorkstationClient(runner=runner)

    handler = _capture()
    try:
        result = client.copy_file_to_guest(
            vmx_path=_VMX, guest_credential=_cred(), source="/h", target="/g",
        )
        with testbase.raises(VMRunCommandError) as excinfo:
            client.run_program_in_guest(
                vmx_path=_VMX,
                guest_credential=_cred(),
                program="/bin/false",
                aspects=AspectsVMWorkstation(raise_on_failure=True),
            )
    finally:
        _release(handler)

    for line in handler.lines(runner=False):
        assert _SECRET not in line

    assert result.status == VMWorkstationActionStatus.FAILED
    assert _SECRET not in result.command
    assert _SECRET not in repr(result)
    assert not any(isinstance(tok, SecretArg) for tok in result.command)

    error = excinfo.value
    assert _SECRET not in error.message
    assert _SECRET not in str(error)
    assert _SECRET not in repr(error)
    assert _SECRET not in error.command
    assert "-gp <redacted>" in error.message


def test_dry_run_result_never_shows_password() -> None:
    runner = MockCommandRunner()
    client = VMWorkstationClient(runner=runner, dry_run=True)

    result = client.copy_file_from_guest(
        vmx_path=_VMX, guest_credential=_cred(), source="/g", target="/h",
    )

    assert result.status == VMWorkstationActionStatus.DRY_RUN
    assert runner.calls == []
    assert _SECRET not in result.command
    assert "<redacted>" in result.command


def test_redact_argv_scrubs_secret_arg_anywhere() -> None:
    argv = ["vmrun", "--token", SecretArg(_SECRET), "list"]
    result = redact_argv(argv=argv)
    assert result == ["vmrun", "--token", "<redacted>", "list"]
    assert not any(isinstance(tok, SecretArg) for tok in result)


def test_mark_secret_argv_wraps_gp_and_vp_values() -> None:
    argv = ["vmrun", "-vp", _VM_SECRET, "-gu", "u", "-gp", _SECRET, "list"]
    marked = mark_secret_argv(argv=argv)

    assert marked == argv
    assert isinstance(marked[2], SecretArg)
    assert isinstance(marked[6], SecretArg)
    assert not isinstance(marked[4], SecretArg)
    assert not isinstance(argv[2], SecretArg)
    assert not isinstance(argv[6], SecretArg)


def test_dispatcher_marks_vp_value_and_redacts_it_in_errors() -> None:
    """
        The package has no -vp verb today; a direct VMRunDispatcher caller
        that passes one still gets it marked and redacted.
    """
    runner = MockCommandRunner(default=_fail())
    dispatcher = VMRunDispatcher(
        runner=runner, vmrun_path="vmrun", host_type="ws",
    )

    with testbase.raises(VMRunCommandError) as excinfo:
        dispatcher.dispatch(
            subcommand_args=["-vp", _VM_SECRET, "start", _VMX, "nogui"],
            detail="start encrypted",
            aspects=AspectsVMWorkstation(raise_on_failure=True),
        )

    sent = runner.calls[0][0]
    assert isinstance(sent[4], SecretArg)
    assert str(sent[4]) == _VM_SECRET

    error = excinfo.value
    assert _VM_SECRET not in error.message
    assert _VM_SECRET not in error.command
    assert "-vp <redacted>" in error.message
