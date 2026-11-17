"""Language-specific import resolution for Tree-sitter languages.

Each resolver maps an import string to repository files (internal) or to an
external package (ecosystem, name). Standard-library imports return neither.
"""

from __future__ import annotations

import re
from collections import defaultdict
from posixpath import basename, dirname, normpath, splitext
from typing import Any

JAVA_STD = ("java.", "javax.", "jdk.", "kotlin.", "kotlinx.", "sun.", "android.")
CARGO_LOCAL = ("crate", "self", "super")
CARGO_STD = ("std", "core", "alloc")
SWIFT_PLATFORM = {"Foundation", "UIKit", "SwiftUI", "Combine", "XCTest", "Dispatch", "AppKit", "CoreData", "os"}


class RepoIndex:
    def __init__(self, files: dict[str, Any]) -> None:
        self.paths = set(files)
        self.by_dir: dict[str, list[str]] = defaultdict(list)
        self.lower = {p.lower(): p for p in self.paths}
        self.namespaces: dict[str, list[str]] = defaultdict(list)
        for p, f in files.items():
            self.by_dir[dirname(p)].append(p)
            ns = (f.analysis if hasattr(f, "analysis") else f).get("namespace")
            if ns:
                self.namespaces[ns].append(p)

    def suffix(self, suffix: str, exts: tuple[str, ...]) -> list[str]:
        suffix = suffix.lower().strip("/")
        out = []
        for ext in exts:
            target = f"{suffix}{ext}"
            out += [orig for low, orig in self.lower.items() if low == target or low.endswith("/" + target)]
        return out


def resolve(parser: str, importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    """Returns (internal target files, external (ecosystem, package) or None)."""
    lang = parser.removeprefix("tree-sitter-")
    fn = _RESOLVERS.get(lang)
    return fn(importer, module, index) if fn else ([], None)


def _java(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    exts = (".java", ".kt")
    if module.endswith(".*"):
        pkg = module[:-2].replace(".", "/")
        targets = [
            p for d, ps in index.by_dir.items() if d.lower().endswith(pkg.lower()) for p in ps if p.endswith(exts)
        ]
    else:
        targets = index.suffix(module.replace(".", "/"), exts)
        if not targets and "." in module:  # nested class / static member import
            targets = index.suffix(module.rsplit(".", 1)[0].replace(".", "/"), exts)
    if targets:
        return targets[:20], None
    if module.startswith(JAVA_STD):
        return [], None
    parts = module.split(".")
    return [], ("maven", ".".join(parts[:2]))


def _go(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    segs = module.split("/")
    best: tuple[int, str] | None = None
    for d in index.by_dir:
        dsegs = d.split("/") if d else []
        n = 0
        while n < min(len(segs), len(dsegs)) and segs[-1 - n] == dsegs[-1 - n]:
            n += 1
        if n and (best is None or n > best[0]) and any(p.endswith(".go") for p in index.by_dir[d]):
            best = (n, d)
    if best is not None and best[1] != dirname(importer):
        return [p for p in index.by_dir[best[1]] if p.endswith(".go") and not p.endswith("_test.go")][:20], None
    if "." not in segs[0]:
        return [], None  # standard library
    return [], ("go", "/".join(segs[:3]) if segs[0] in ("github.com", "gitlab.com", "bitbucket.org") else module)


def _rust(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    base = dirname(importer)
    if module.startswith("mod:"):
        name = module[4:]
        stem = (
            base
            if basename(importer) in ("main.rs", "lib.rs", "mod.rs")
            else f"{base}/{splitext(basename(importer))[0]}"
        )
        for cand in (f"{stem}/{name}.rs", f"{stem}/{name}/mod.rs", f"{base}/{name}.rs", f"{base}/{name}/mod.rs"):
            cand = cand.lstrip("/")
            if cand in index.paths:
                return [cand], None
        return [], None
    segs = module.split("::")
    if segs[0] in CARGO_LOCAL:
        root = base
        if segs[0] == "crate":
            parts = importer.split("/")
            root = "/".join(parts[: parts.index("src") + 1]) if "src" in parts else base
        elif segs[0] == "super":
            root = dirname(base)
        rest = [s for s in segs[1:] if s != "*"]
        for n in range(len(rest), 0, -1):
            stem = "/".join([root, *rest[:n]]).lstrip("/")
            for cand in (f"{stem}.rs", f"{stem}/mod.rs"):
                if cand in index.paths:
                    return [cand], None
        return [], None
    if segs[0] in CARGO_STD:
        return [], None
    return [], ("cargo", segs[0].replace("_", "-"))


def _csharp(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    targets = [p for p in index.namespaces.get(module, []) if p != importer]
    if targets:
        return targets[:20], None
    if module.startswith(("System", "Microsoft.Extensions")) and not module.startswith("Microsoft.AspNetCore"):
        return [], None
    parts = module.split(".")
    return [], ("nuget", ".".join(parts[:2]))


def _php(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    segs = module.replace("\\", "/").split("/")
    for n in range(min(4, len(segs)), 1, -1):
        targets = index.suffix("/".join(segs[-n:]), (".php",))
        if targets:
            return targets[:5], None
    return [], ("composer", segs[0].lower())


def _ruby(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    if module.startswith("relative:"):
        cand = normpath(f"{dirname(importer)}/{module[9:]}").lstrip("./")
        cand = cand if cand.endswith(".rb") else cand + ".rb"
        return ([cand] if cand in index.paths else []), None
    for cand in (f"lib/{module}.rb", f"{module}.rb"):
        if cand in index.paths:
            return [cand], None
    return [], ("rubygems", module.split("/")[0])


def _c(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    if module.startswith("system:"):
        return [], None
    name = module.removeprefix("include:")
    cand = normpath(f"{dirname(importer)}/{name}").lstrip("./")
    if cand in index.paths:
        return [cand], None
    targets = index.suffix(name, ("",))
    return targets[:3], None


def _swift(importer: str, module: str, index: RepoIndex) -> tuple[list[str], tuple[str, str] | None]:
    if module in SWIFT_PLATFORM:
        return [], None
    # Swift targets: Sources/<Module>/…
    targets = [
        p for d, ps in index.by_dir.items() if re.search(rf"(^|/)Sources/{re.escape(module)}(/|$)", d) for p in ps
    ]
    return (targets[:20], None) if targets else ([], ("swiftpm", module))


_RESOLVERS = {
    "java": _java,
    "kotlin": _java,
    "go": _go,
    "rust": _rust,
    "c_sharp": _csharp,
    "php": _php,
    "ruby": _ruby,
    "c": _c,
    "cpp": _c,
    "swift": _swift,
}
