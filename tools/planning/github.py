"""A thin client over the GitHub CLI (``gh``): REST calls and GraphQL with retries.

This is the only planning module that starts a process, the same rule the ``adlab`` package
applies to its infrastructure adapters. Everything else receives a ``GitHub`` instance, so tests
can pass a fake one.
"""

import json
import shutil
import subprocess
import time
from collections.abc import Callable

JSON = dict[str, "JSON"] | list["JSON"] | str | int | float | bool | None

# GitHub answers these during incidents or under load; every mutation used here is idempotent,
# so retrying converges to the same state.
TRANSIENT = (
    "Something went wrong",
    "502",
    "503",
    "504",
    "timeout",
    "Bad Gateway",
    "secondary rate limit",
    "empty response",
)


class GitHubError(RuntimeError):
    """A ``gh`` call failed for a reason a retry does not fix."""


def _literal(value: JSON) -> str:
    """Render a value as a GraphQL literal; upper-case words such as ``GREEN`` are enum values."""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key}: {_literal(item)}" for key, item in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_literal(item) for item in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str) and value.isupper() and value.replace("_", "").isalpha():
        return value
    return json.dumps(value)  # JSON strings and numbers are valid GraphQL literals


class GitHub:
    """Run ``gh`` against one repository.

    Args:
        repo: ``owner/name`` of the repository.
        attempts: GraphQL attempts before giving up on a transient error.
        sleep: Called with the backoff in seconds; injectable to keep tests fast.
    """

    def __init__(
        self, repo: str, attempts: int = 5, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        executable = shutil.which("gh")
        if executable is None:
            raise GitHubError("the GitHub CLI (gh) is not installed or not on PATH")
        self.repo = repo
        self.owner = repo.split("/", 1)[0]
        self.name = repo.split("/", 1)[1]
        self._gh = executable
        self._attempts = attempts
        self._sleep = sleep

    def run(self, *args: str) -> JSON:
        """Run a ``gh`` command and return its JSON output (or raw text, or None).

        Args:
            *args: Arguments after ``gh``.

        Returns:
            The parsed output.

        Raises:
            GitHubError: When ``gh`` exits with an error.
        """
        result = subprocess.run(  # noqa: S603  # fixed executable, argument list, no shell
            [self._gh, *args], capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            raise GitHubError(f"gh {' '.join(args[:3])}: {result.stderr.strip()}")
        out = result.stdout.strip()
        try:
            return json.loads(out) if out else None
        except json.JSONDecodeError:
            return out

    def graphql(self, query: str, **variables: str | int) -> dict[str, JSON]:
        """Run a GraphQL request, retrying transient failures with exponential backoff.

        Args:
            query: The query or mutation document.
            **variables: Values for its ``$variables``.

        Returns:
            The response's ``data`` object.

        Raises:
            GitHubError: On a non-transient error, or when every attempt failed.
        """
        args = ["api", "graphql", "-f", f"query={query}"]
        for name, value in variables.items():
            args += ["-F" if isinstance(value, int) else "-f", f"{name}={value}"]
        problem = ""
        for attempt in range(1, self._attempts + 1):
            result = subprocess.run(  # noqa: S603  # fixed executable, argument list, no shell
                [self._gh, *args], capture_output=True, text=True, check=False
            )
            try:
                payload = json.loads(result.stdout or "{}")
            except json.JSONDecodeError:
                payload = {}
            if result.returncode == 0 and not payload.get("errors") and "data" in payload:
                return payload["data"]
            problem = str(payload.get("errors") or result.stderr.strip() or "empty response")
            if not any(marker in problem for marker in TRANSIENT):
                break
            if attempt < self._attempts:
                self._sleep(5 * 2 ** (attempt - 1))
        raise GitHubError(f"GraphQL failed: {problem}")

    def mutate_many(
        self, mutation: str, inputs: list[dict[str, JSON]], selection: str, chunk: int = 10
    ) -> list[JSON]:
        """Run one mutation for many inputs, ``chunk`` aliased calls per request.

        Args:
            mutation: Mutation name, e.g. ``updateProjectV2ItemFieldValue``.
            inputs: One ``input`` object per call.
            selection: Fields to select from each payload.
            chunk: Calls per HTTP request; small enough to stay under GitHub's timeouts.

        Returns:
            One payload per input, in order.
        """
        results: list[JSON] = []
        for start in range(0, len(inputs), chunk):
            part = inputs[start : start + chunk]
            body = "\n".join(
                f"m{i}: {mutation}(input: {_literal(item)}) {{ {selection} }}"
                for i, item in enumerate(part)
            )
            data = self.graphql(f"mutation {{\n{body}\n}}")
            results += [data[f"m{i}"] for i in range(len(part))]
            self._sleep(1)  # stay well under the secondary rate limits
        return results
