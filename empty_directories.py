"""Preview and remove empty directories without following filesystem links."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass


@dataclass(frozen=True)
class EmptyDirectoryPreview:
    root: str
    paths: tuple[str, ...]
    skipped: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class EmptyDirectoryRemoval:
    removed: tuple[str, ...]
    failed: tuple[tuple[str, str], ...]


class PreviewChangedError(RuntimeError):
    """The filesystem changed after the displayed preview."""


def _is_reparse_point(path: str) -> bool:
    details = os.lstat(path)
    return stat.S_ISLNK(details.st_mode) or bool(
        getattr(details, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _is_git_checkout(path: str) -> bool:
    return os.path.lexists(os.path.join(path, ".git")) or (
        os.path.isfile(os.path.join(path, "HEAD"))
        and os.path.isdir(os.path.join(path, "objects"))
    )


def scan_empty_directories(root: str) -> EmptyDirectoryPreview:
    """Find directories that become empty after removing empty descendants.

    The selected root is never included. Links, junctions, and nested Git
    checkouts are boundaries, even when they contain empty directories.
    """
    root = os.path.abspath(root)
    if not os.path.isdir(root) or _is_reparse_point(root):
        raise ValueError("Choose an existing directory that is not a link or junction.")

    removable: set[str] = set()
    skipped: list[tuple[str, str]] = []
    children: dict[str, tuple[list[str], bool]] = {}
    pending = [(root, False)]

    while pending:
        path, visited = pending.pop()
        if visited:
            child_paths, has_other_entries = children[path]
            if path != root and not has_other_entries and all(
                child in removable for child in child_paths
            ):
                removable.add(path)
            continue

        try:
            if _is_reparse_point(path):
                skipped.append((path, "link or junction"))
                continue
            if path != root and _is_git_checkout(path):
                skipped.append((path, "nested Git checkout"))
                continue
            with os.scandir(path) as scan:
                entries = list(scan)
        except OSError as error:
            skipped.append((path, str(error)))
            continue

        child_paths: list[str] = []
        has_other_entries = False
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False) and not _is_reparse_point(entry.path):
                    child_paths.append(entry.path)
                else:
                    has_other_entries = True
            except OSError:
                has_other_entries = True

        children[path] = (child_paths, has_other_entries)
        pending.append((path, True))
        pending.extend((child, False) for child in child_paths)

    paths = tuple(sorted(removable, key=lambda path: (-path.count(os.sep), os.path.normcase(path))))
    return EmptyDirectoryPreview(root, paths, tuple(sorted(skipped)))


def remove_empty_directories(preview: EmptyDirectoryPreview) -> EmptyDirectoryRemoval:
    """Remove exactly the still-empty preview paths, deepest first."""
    current = scan_empty_directories(preview.root)
    if current != preview:
        raise PreviewChangedError("Directories changed since preview. Scan again before removing.")

    removed: list[str] = []
    failed: list[tuple[str, str]] = []
    root_key = os.path.normcase(preview.root)

    for path in preview.paths:
        try:
            if os.path.commonpath((preview.root, path)) != preview.root or path == preview.root:
                raise ValueError("Directory is outside the selected root.")
            if _is_reparse_point(preview.root):
                raise ValueError("Selected root is now a link or junction.")
            ancestor = path
            while os.path.normcase(ancestor) != root_key:
                if _is_reparse_point(ancestor):
                    raise ValueError("Directory is now a link or junction.")
                ancestor = os.path.dirname(ancestor)
            os.rmdir(path)
            removed.append(path)
        except (OSError, ValueError) as error:
            failed.append((path, str(error)))

    return EmptyDirectoryRemoval(tuple(removed), tuple(failed))
