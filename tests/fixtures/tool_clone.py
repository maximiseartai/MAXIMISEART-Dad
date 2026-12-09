"""Klon narzędzia w testach: prawdziwy Git, lokalne repozytorium „origin” zamiast GitHuba.

``tool_repository`` buduje w katalogu testu repozytorium wydawcy (tu Maks
commituje nowe wersje), jego kopię bez katalogu roboczego jako „origin” i klon
narzędzia taty na pierwszym commicie. ``publish`` dodaje do `main` w „origin”
nowy commit i, jak Maks, wydaje go jako następne Wydanie (``released``);
``release`` robi to później. ``in_clone`` robi w klonie to, co mógłby zrobić ktoś przy
komputerze taty; ``state`` to wszystko, co aktualizacja mogłaby w klonie
zmienić. ``unreachable_origin``, ``origin_asking_for_login``, ``origin_behind_token`` i ``origin_that_stalls`` to GitHub
bez internetu, GitHub, który prosi o logowanie, prywatne repozytorium za tokenem i GitHub, którego odpowiedź stoi, wszystkie na tym komputerze. Żaden
pomocnik nie łączy się z siecią.

Każdy test dostaje własne trzy repozytoria, ale proces testów buduje Gitem każdą
pierwszą wersję tylko raz i potem ją kopiuje (``built_once``).
"""

from __future__ import annotations

import base64
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

from atrapy.serwer_http import serwer_http
from rozliczenia.centrum.scope import WORKSTATION_FILE
from rozliczenia.centrum.settings.folders import SETTINGS_FILE
from rozliczenia.centrum.settings.history import HISTORY_FILE
from rozliczenia.centrum.settings.memory import MEMORY_DIRECTORY
from rozliczenia.centrum.tool_freshness import GitHubReleases, PublishedRelease
from rozliczenia.centrum.tool_update import Release, newest_on_main

from tests.fixtures.fake_cli import fake_cli
from tests.fixtures.git_repo import built_once
from tests.fixtures.potomne import wait_for

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]

# Pliki pierwszej wersji narzędzia: śledzona konfiguracja wykonawców sprzed #161 i biblioteki.
FIRST_VERSION: Mapping[str, str] = {
    "pyproject.toml": '[project]\nname = "narzedzie"\nversion = "0.1.0"\n',
    "requirements.txt": "openpyxl>=3.1.5\n",
    "config/worker_mapping.yaml": "schema_version: 1\nworkers:\n  przyklad: Przykładowy Wykonawca\n",
    "config/worker_mapping.example.yaml": "schema_version: 1\nworkers:\n  przyklad: Przykładowy Wykonawca\n",
    "src/narzedzie.py": "WERSJA = 1\n",
}
NEW_REQUIREMENTS = "openpyxl>=3.1.5\nfastapi>=0.115\n"
_IDENTITY = {
    "GIT_AUTHOR_NAME": "Maks Testowy",
    "GIT_AUTHOR_EMAIL": "maks@example.invalid",
    "GIT_COMMITTER_NAME": "Maks Testowy",
    "GIT_COMMITTER_EMAIL": "maks@example.invalid",
}


def isolated_git_environment() -> dict[str, str]:
    """Środowisko Gita testów z Maksem jako autorem commitów."""

    return os.environ | _IDENTITY


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(directory), *args],
        env=isolated_git_environment(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, f"git {' '.join(args)}: {result.stderr}{result.stdout}"
    return result.stdout.strip()


def git_failing_on(tmp_path: Path, *words: str) -> Path:
    """Prawdziwy Git, w którym polecenie ze wszystkimi ``words`` kończy się błędem i niczego nie zmienia."""

    real = shutil.which("git")
    assert real is not None
    return fake_cli(
        tmp_path,
        "git",
        "import subprocess, sys\n"
        f"if all(word in sys.argv for word in {list(words)!r}):\n"
        "    sys.exit(128)\n"
        f"sys.exit(subprocess.call([{real!r}, *sys.argv[1:]]))\n",
    )


@dataclass(frozen=True)
class _History:
    """Historia repozytorium odczytana Gitem raz: rodzice każdego commitu, tagi z ich commitami i czubek `main`."""

    parents: Mapping[str, tuple[str, ...]]
    tags: tuple[tuple[str, str], ...]
    main: str

    @classmethod
    def of(cls, origin: Path) -> _History:
        parents: dict[str, tuple[str, ...]] = {}
        for line in git(origin, "rev-list", "--all", "--parents").splitlines():
            commit, *of_commit = line.split()
            parents[commit] = tuple(of_commit)
        peeled = "%(refname:strip=2) %(if)%(*objectname)%(then)%(*objectname)%(else)%(objectname)%(end)"
        listed = git(origin, "for-each-ref", "--sort=refname", f"--format={peeled}", "refs/tags").splitlines()
        tags = tuple((tag, commit) for tag, commit in (line.split() for line in listed))
        return cls(parents, tags, git(origin, "rev-parse", "main"))

    def commit(self, name: str) -> str | None:
        """Commit ``<commit>`` albo ``<commit>~k`` (k-ty przodek po pierwszych rodzicach); ``None``, gdy go nie ma."""

        commit, back, steps = name.partition("~")
        if commit not in self.parents or (back and not steps.isdigit()):
            return None
        for _ in range(int(steps or 0)):
            first = self.parents[commit][:1]
            if not first:
                return None
            commit = first[0]
        return commit

    def comparison(self, base: str, head: str) -> dict[str, object] | None:
        """Strona porównania GitHuba bez commitów i plików: stan ``head`` względem ``base`` i liczby commitów;
        ``None``, gdy jednego z nich nie ma (``commit``)."""

        base_commit, head_commit = self.commit(base), self.commit(head)
        if base_commit is None or head_commit is None:
            return None
        of_base, of_head = self._ancestors(base_commit), self._ancestors(head_commit)
        ahead, behind = len(of_head - of_base), len(of_base - of_head)
        status = "identical" if ahead == behind == 0 else "ahead" if behind == 0 else "behind" if ahead == 0 else "diverged"
        return {"status": status, "ahead_by": ahead, "behind_by": behind, "commits": [], "files": []}

    def _ancestors(self, commit: str) -> set[str]:
        found: set[str] = set()
        waiting = [commit]
        while waiting:
            current = waiting.pop()
            if current not in found:
                found.add(current)
                waiting.extend(self.parents[current])
        return found


def _write(root: Path, files: Mapping[str, str | None]) -> None:
    for name, content in files.items():
        path = root / name
        if content is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")


@dataclass(frozen=True)
class ToolRepository:
    publisher: Path
    origin: Path
    clone: Path

    def publish(
        self, files: Mapping[str, str | None], *, untrack: tuple[str, ...] = (), released: bool = True
    ) -> str:
        """Nowy commit na `main` w „origin”: ``files`` zmienia pliki (``None`` usuwa), ``untrack`` przestaje je śledzić.

        ``released=False`` to zmiana na `main`, która nie weszła do żadnego Wydania.
        """

        _write(self.publisher, files)
        if untrack:
            git(self.publisher, "rm", "--cached", "--quiet", *untrack)
        git(self.publisher, "add", "--all")
        git(self.publisher, "commit", "--quiet", "--message", "Nowa wersja narzędzia")
        git(self.publisher, "push", "--quiet", "origin", "main")
        if released:
            self.release()
        return git(self.publisher, "rev-parse", "HEAD")

    def release(self, commit: str = "HEAD", tag: str | None = None, *, annotated: bool = False) -> str:
        """Wydanie ``commit`` w „origin”: tag ``tag`` albo następny numer po najnowszym Wydaniu, z opisem albo bez."""

        name = tag or _next_release(git(self.publisher, "tag", "--list", "v*").split())
        git(self.publisher, "tag", *(["--annotate", "--message", f"Wydanie {name}"] if annotated else []), name, commit)
        git(self.publisher, "push", "--quiet", "origin", f"refs/tags/{name}")
        return name

    def github_releases(self) -> GitHubReleases:
        """Odpowiedź „origin” o najnowszym Wydaniu na `main`, wybranym jak w Centrum (``newest_on_main``)."""

        commits = {tag: git(self.origin, "rev-parse", f"{tag}^{{commit}}") for tag in git(self.origin, "tag").split()}
        tips = frozenset(git(self.origin, "rev-list", "--first-parent", "main").split())
        newest = newest_on_main(commits, lambda commit: commit in tips)
        return GitHubReleases(newest.commit, None if newest.release is None else newest.release.tag)

    def published(self) -> tuple[PublishedRelease, ...]:
        """Opublikowane Wydania: tagi „origin” nie mają GitHub Release z notką."""

        return ()

    def head(self) -> str:
        return git(self.clone, "rev-parse", "HEAD")

    def in_clone(self, *args: str) -> str:
        return git(self.clone, *args)

    def read(self, name: str) -> str:
        return (self.clone / name).read_text(encoding="utf-8")

    def write(self, name: str, content: str) -> None:
        _write(self.clone, {name: content})

    def state(self) -> tuple[str, str, Mapping[str, str]]:
        """Commit, gałąź (albo ``HEAD`` bez gałęzi) i treść każdego pliku klonu poza ``.git``."""

        files = {
            path.relative_to(self.clone).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted(self.clone.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(self.clone).parts
        }
        return self.head(), git(self.clone, "rev-parse", "--abbrev-ref", "HEAD"), files


def copy_centrum_runtime(destination: Path) -> Path:
    """Kopia narzędzia z Centrum i krokiem instalacji skrótu, bez ustawień i dziennika taty."""

    destination.mkdir(parents=True)
    for name in (
        "run_centrum.py",
        "install_centrum_shortcut.py",
        "pyproject.toml",
        ".gitignore",
    ):
        shutil.copy2(REPOSITORY_ROOT / name, destination)
    shutil.copytree(REPOSITORY_ROOT / "src", destination / "src", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(
        REPOSITORY_ROOT / "config",
        destination / "config",
        ignore=shutil.ignore_patterns(SETTINGS_FILE, HISTORY_FILE, MEMORY_DIRECTORY, WORKSTATION_FILE),
    )
    return destination


def tool_repository(directory: Path, files: Mapping[str, str] = FIRST_VERSION) -> ToolRepository:
    """Wydawca z pierwszą wersją ``files``, „origin” bez katalogu roboczego i klon taty na tym samym commicie."""

    def build(template: Path) -> None:
        (template / "wydawca").mkdir()
        _write(template / "wydawca", files)
        _publish_first_version(template)

    built_once(directory, build, *sorted(files.items()))
    return ToolRepository(directory / "wydawca", directory / "origin.git", directory / "narzedzie")


def centrum_tool_repository(directory: Path, files: Mapping[str, str] | None = None) -> ToolRepository:
    """Jak ``tool_repository``, ale pierwsza wersja to prawdziwe Centrum rozliczeń (``copy_centrum_runtime``).

    ``files`` podmienia albo dodaje pliki tej pierwszej wersji.
    """

    def build(template: Path) -> None:
        _write(copy_centrum_runtime(template / "wydawca"), files or {})
        _publish_first_version(template)

    built_once(directory, build, *sorted((files or {}).items()))
    return ToolRepository(directory / "wydawca", directory / "origin.git", directory / "narzedzie")


def _publish_first_version(directory: Path) -> None:
    """Commit i Wydanie ``v0.1.0`` plików wydawcy w ``directory``, „origin” i klon taty obok niego."""

    publisher, origin = directory / "wydawca", directory / "origin.git"
    git(publisher, "init", "--quiet", "--initial-branch", "main")
    git(publisher, "add", "--all")
    git(publisher, "commit", "--quiet", "--message", "Pierwsza wersja narzędzia")
    git(directory, "clone", "--quiet", "--bare", str(publisher), str(origin))
    git(publisher, "remote", "add", "origin", str(origin))
    git(publisher, "tag", "v0.1.0")
    git(publisher, "push", "--quiet", "origin", "refs/tags/v0.1.0")
    git(directory, "clone", "--quiet", str(origin), str(directory / "narzedzie"))


def _next_release(tags: list[str]) -> str:
    newest = max((release for tag in tags if (release := Release.of_tag(tag)) is not None), default=None)
    if newest is None:
        return "v0.1.0"
    major, minor, patch = newest.number
    return f"v{major}.{minor}.{patch + 1}"


FREE_PORTS = range(20000, 32768)
"""Porty ``free_port``: poniżej zakresu, z którego system sam daje porty (bind na port 0, port źródłowy połączenia):
Linux od 32768, Windows i macOS od 49152."""


def free_port() -> int:
    """Port, na którym teraz nikt nie słucha, dla procesu, który test uruchamia z numerem portu.

    Proces zbinduje go dopiero po starcie, więc port spoza zakresu systemu nie trafi w tym czasie do serwera, który bierze
    port od systemu (Atrapa efenix sąsiedniego workera pytest), ani do połączenia jako port źródłowy (#1917, #1918). Proces
    testu, który może sam wziąć port od systemu i go podać, nie potrzebuje ``free_port`` (``centrum_w_procesie``).
    """

    for port in random.sample(FREE_PORTS, 50):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise AssertionError(f"Żaden z 50 losowych portów z {FREE_PORTS} nie jest wolny.")


def centrum_health(
    port: int, *, commit: str | None = None, process: subprocess.Popen[str] | None = None, timeout_s: float = 60
) -> dict[str, object]:
    """``/api/health`` Centrum na porcie; z ``commit`` dopiero odpowiedź Centrum w tym commicie (skróconym).

    Gdy przez ``timeout_s`` nikt nie odpowiedział, rzuca ostatni ``OSError`` połączenia z notą, co port odpowiadał po
    kolei w tym czasie (``_what_the_port_said``), a gdy odpowiadało Centrum w innym commicie, ``AssertionError`` z jego
    odpowiedzią. ``process``, który skończył się, zanim Centrum odpowiedziało, to ``AssertionError`` z jego kodem wyjścia
    i konsolą.
    """

    answers: list[dict[str, object]] = []
    failures: list[tuple[float, OSError]] = []
    start = time.monotonic()

    def answered() -> bool:
        asked = time.monotonic() - start
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
                body = json.load(response)
        except OSError as failure:
            failures.append((asked, failure))
            if process is not None and process.poll() is not None:
                output = process.stdout.read() if process.stdout else ""
                raise AssertionError(f"Centrum zakończyło się kodem {process.returncode}:\n{output}") from failure
            return False
        assert isinstance(body, dict)
        answers.append(body)
        return commit is None or body["commit"] == commit[:7]

    if not wait_for(answered, timeout_s, every=0.1):
        if answers:
            raise AssertionError(f"Centrum nie odpowiedziało w commicie {commit}: {answers[-1]}")
        last = failures[-1][1]
        last.add_note(_what_the_port_said(failures))
        raise last
    return answers[-1]


def _what_the_port_said(failures: Sequence[tuple[float, OSError]]) -> str:
    """Kolejne odcinki pytań o ``health`` z tą samą odpowiedzią portu: w których sekundach od pierwszego pytania padły,
    ile ich było i co port odpowiedział. Mówią, czy w tym czasie ktoś słuchał na porcie, a jeśli tak, czy przyjmował połączenia."""

    lines = ["Co odpowiadał port na kolejne pytania o health:"]
    for answer, group in itertools.groupby(failures, key=lambda failure: _port_answer(failure[1])):
        seconds = [at for at, _ in group]
        lines.append(f"  {seconds[0]:.1f}-{seconds[-1]:.1f} s, {len(seconds)}×: {answer}")
    return "\n".join(lines)


def _port_answer(failure: OSError) -> str:
    """``urlopen`` zamienia na ``URLError`` tylko błąd połączenia i wysłania pytania, a błąd odczytu odpowiedzi rzuca
    bez zmian, więc typ mówi, czy port przyjął połączenie."""

    if isinstance(failure, urllib.error.HTTPError):
        return f"odpowiedź HTTP {failure.code}"
    if isinstance(failure, urllib.error.URLError):
        reason = failure.reason
        if isinstance(reason, ConnectionRefusedError):
            return "odmowa połączenia: nikt nie słucha"
        if isinstance(reason, TimeoutError):
            return "połączenie nieprzyjęte przez 1 s: na Windows nikt nie słucha (odmowę Windows daje dopiero po 2 s)"
        return f"połączenie nieudane: {type(reason).__name__}"
    if isinstance(failure, TimeoutError):
        return "połączenie przyjęte, bez odpowiedzi przez 1 s: port trzyma proces, który nie odpowiada"
    return f"połączenie przyjęte, potem {type(failure).__name__}"


def unreachable_origin() -> str:
    """Adres HTTP na tym komputerze, pod którym nikt nie słucha: jak GitHub bez internetu."""

    return f"http://127.0.0.1:{free_port()}/MAXIMISEART-Dad.git"


class _LoginRequired(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def origin_asking_for_login() -> Iterator[str]:
    with serwer_http(_LoginRequired, name="github-logowanie") as server:
        yield f"{server.url}/MAXIMISEART-Dad.git"


class _BehindToken(BaseHTTPRequestHandler):
    """GitHub z prywatnym repozytorium: ``git http-backend`` za nagłówkiem z ``key``, bez niego prośba o logowanie."""

    origin: Path
    key: str

    def do_GET(self) -> None:
        self._answer(b"")

    def do_POST(self) -> None:
        self._answer(self.rfile.read(int(self.headers.get("Content-Length", "0"))))

    def _answer(self, body: bytes) -> None:
        # ZEWNĘTRZNE: GitHub przyjmuje token jako hasło Basic przy dowolnej nazwie użytkownika (docs.github.com, Using a personal access token on the command line)
        pair = base64.b64decode(self.headers.get("Authorization", "Basic ").removeprefix("Basic ")).decode()
        if pair.partition(":")[2] != self.key:
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        path, _, query = self.path.partition("?")
        backend = subprocess.run(
            ["git", "http-backend"],
            input=body,
            capture_output=True,
            check=True,
            env=os.environ
            | {
                "GIT_PROJECT_ROOT": str(self.origin.parent),
                "GIT_HTTP_EXPORT_ALL": "1",
                "PATH_INFO": f"/{self.origin.name}{path.removeprefix('/MAXIMISEART-Dad.git')}",
                "QUERY_STRING": query,
                "REQUEST_METHOD": self.command,
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                "CONTENT_LENGTH": str(len(body)),
                "HTTP_CONTENT_ENCODING": self.headers.get("Content-Encoding", ""),
                "GIT_PROTOCOL": self.headers.get("Git-Protocol", ""),
            },
        )
        head, _, payload = backend.stdout.partition(b"\r\n\r\n")
        fields = dict(line.split(": ", 1) for line in head.decode().split("\r\n"))
        self.send_response(int(fields.pop("Status", "200").split()[0]))
        for name, value in fields.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def origin_behind_token(origin: Path, key: str) -> Iterator[str]:
    """Repozytorium ``origin`` jako prywatne repozytorium narzędzia na GitHubie: pobiera tylko Git z tokenem ``key``."""

    handler = type("_BehindThisToken", (_BehindToken,), {"origin": origin, "key": key})
    with serwer_http(handler, name="github-prywatne") as server:
        yield f"{server.url}/MAXIMISEART-Dad.git"


class _Stalling(BaseHTTPRequestHandler):
    """Odpowiada Gitowi nagłówkiem i początkiem treści, a resztę trzyma, dopóki serwer nie ``released``."""

    released: threading.Event

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/x-git-upload-pack-advertisement")
        self.send_header("Content-Length", "100000")
        self.end_headers()
        self.wfile.write(b"001e# service=git-upload-pack\n")
        self.wfile.flush()
        self.released.wait()

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def origin_that_stalls() -> Iterator[str]:
    """Serwer HTTP na tym komputerze, który zaczyna odpowiadać Gitowi i staje: jak zerwane w trakcie łącze taty."""

    released = threading.Event()
    handler = type("_StallingUntilReleased", (_Stalling,), {"released": released})
    with serwer_http(handler, name="github-wstrzymany") as server:
        try:
            yield f"{server.url}/MAXIMISEART-Dad.git"
        finally:
            released.set()


class FakeInstaller:
    """Instalator bibliotek w miejscu pip: zapamiętuje plik wymagań z jego treścią i kończy się ``succeeds``.

    ``hold`` zatrzymuje każdą instalację, dopóki test jej nie puści (``set``).
    """

    def __init__(self, *, succeeds: bool = True, hold: threading.Event | None = None) -> None:
        self.succeeds = succeeds
        self.hold = hold
        self.installed: list[tuple[Path, str]] = []

    def __call__(self, requirements: Path) -> bool:
        self.installed.append((requirements, requirements.read_text(encoding="utf-8")))
        if self.hold is not None:
            self.hold.wait()
        return self.succeeds


@contextmanager
def github_api_of(origin: Path, *, asked: list[str] | None = None) -> Iterator[str]:
    """API GitHuba (lista tagów, czubek `main` i porównanie commitów) dla repozytorium ``origin`` z historii, którą
    Git odczytuje raz, gdy blok się zaczyna; ścieżka każdego pytania trafia do ``asked``.

    Odpowiedź nie uruchamia Gita, więc jej czas nie zależy od obciążenia komputera i limit czasu ``releases_from``
    mierzy tylko kod narzędzia, a zmiana ``origin`` w bloku do API nie trafia. Adres zwrócony przez blok to repozytorium w tym API (``github.TOOL_API``). Porównanie
    przyjmuje commity tak jak GitHub, także ``<commit>~k``, a commitu, którego nie ma (``~k`` sprzed pierwszego
    commitu), nie zna (404).
    """

    history = _History.of(origin)

    class _Api(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if asked is not None:
                asked.append(self.path)
            compared = self.path.removeprefix("/repo/compare/").removesuffix("?per_page=1&page=2").split("...")
            if self.path == "/repo/tags?per_page=100":
                self._answer(json.dumps([{"name": tag, "commit": {"sha": commit}} for tag, commit in history.tags]))
            elif self.path == "/repo/git/ref/heads/main":
                self._answer(json.dumps({"ref": "refs/heads/main", "object": {"sha": history.main}}))
            elif (
                self.path.startswith("/repo/compare/")
                and len(compared) == 2
                and (page := history.comparison(*compared)) is not None
            ):
                self._answer(json.dumps(page))
            else:
                self.send_response(404)
                self.end_headers()

        def _answer(self, body: str) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            pass

    with serwer_http(_Api, name="atrapa-api-github") as server:
        yield f"{server.url}/repo"
