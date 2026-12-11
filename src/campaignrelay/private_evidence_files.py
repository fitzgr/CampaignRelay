"""Local file boundary for the offline Growth Advisor."""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
from typing import Any

LIMIT = 20 * 1024 * 1024


def reject_links(path: Path) -> None:
    for item in (path, *path.parents):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Linked private path")


def private_permissions(path: Path, *, create: bool = False) -> None:
    """Verify the private path, initializing security only on newly created paths."""
    reject_links(path)
    if os.name != "nt":
        info = path.stat()
        if info.st_uid != getattr(os, "getuid")() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("Private path permissions are too broad")
        return
    command = r"""
        $ErrorActionPreference = 'Stop'
        $path = $env:CAMPAIGNRELAY_PRIVATE_PATH
        $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
        $isDirectory = [System.IO.Directory]::Exists($path)
        $create = $env:CAMPAIGNRELAY_PRIVATE_CREATE -eq '1'
        if ($create -and $isDirectory) {
            $acl = [System.Security.AccessControl.DirectorySecurity]::new()
            $acl.SetOwner($sid)
            $acl.SetAccessRuleProtection($true, $false)
            $acl.SetAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new(
                $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))
            [System.IO.Directory]::SetAccessControl($path, $acl)
        }
        $acl = if ($isDirectory) { [System.IO.Directory]::GetAccessControl($path) }
               else { [System.IO.File]::GetAccessControl($path) }
        $rules = @($acl.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier]))
        if ($rules.Count -eq 0 -or @($rules | Where-Object { $_.IdentityReference -ne $sid }).Count) {
            throw 'Private path ACL is too broad'
        }
        if ($create -and -not $isDirectory) {
            # The token's default owner can be a group even with an owner-only inherited ACL.
            $acl.SetOwner($sid)
            [System.IO.File]::SetAccessControl($path, $acl)
            $acl = [System.IO.File]::GetAccessControl($path)
        }
        if ($acl.GetOwner([System.Security.Principal.SecurityIdentifier]) -ne $sid) {
            throw 'Unexpected private path owner'
        }
    """
    subprocess.run(
        [str(Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
         "-NoProfile", "-NonInteractive", "-Command", command],
        env=os.environ | {"CAMPAIGNRELAY_PRIVATE_PATH": str(path),
                          "CAMPAIGNRELAY_PRIVATE_CREATE": str(int(create))},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=True, timeout=15,
    )


def initialize(root: Path) -> None:
    reject_links(root.parent)
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        private_permissions(root)
    else:
        private_permissions(root, create=True)
    for name in ("inbox", "approvals"):
        folder = root / name
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            private_permissions(folder)
        else:
            private_permissions(folder, create=True)


def read_private(path: Path) -> bytes:
    private_permissions(path)
    with path.open("rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
            raise ValueError("Unauthorized input file type or size")
        data = file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Input size exceeded")
    return data


def parse_document(raw: bytes) -> dict[str, Any]:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            if name in result:
                raise ValueError("Duplicate JSON key")
            result[name] = value
        return result

    def reject_constant(_: str) -> None:
        raise ValueError("Non-finite JSON value")

    record = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
    if not isinstance(record, dict):
        raise ValueError("Expected a JSON object")
    return record
