"""Secret handling. Sensitive files are recorded by path only (flagged and
excluded) and are never downloaded. Text that is stored (e.g. a README
excerpt) is passed through `redact`."""

from __future__ import annotations

import fnmatch
import re
from posixpath import basename

# Matched against the lower-cased file name.
_SENSITIVE_NAME_GLOBS = (
    ".env",
    ".env.*",
    "*.env",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "*.ppk",
    "*.kdbx",
    "*.tfstate",
    "*.tfstate.*",
    "*.tfvars",
    "id_rsa*",
    "id_dsa*",
    "id_ecdsa*",
    "id_ed25519*",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    ".htpasswd",
    ".dockercfg",
    "credentials",
    "credentials.*",
    "*credentials*.json",
    "service-account*.json",
    "*serviceaccount*.json",
    "secrets.*",
    "*.secret",
    "*.secrets",
    "kubeconfig",
    "*.mobileprovision",
    "google-services.json",
    "googleservice-info.plist",
)
# Templates are safe to *list* and to classify, but are still never fetched.
_TEMPLATE_SUFFIXES = (".example", ".sample", ".template", ".dist", ".defaults")
_SENSITIVE_DIR_PARTS = {".aws", ".ssh", ".gnupg", ".docker"}


def is_env_template(path: str) -> bool:
    name = basename(path).lower()
    return name.startswith(".env") and name.endswith(_TEMPLATE_SUFFIXES)


def sensitive_reason(path: str) -> str | None:
    """Return why a path must be excluded, or None."""
    lower = path.lower()
    name = basename(lower)
    if any(part in _SENSITIVE_DIR_PARTS for part in lower.split("/")[:-1]):
        return "sensitive directory"
    if is_env_template(path):
        return None
    for pattern in _SENSITIVE_NAME_GLOBS:
        if fnmatch.fnmatchcase(name, pattern):
            return "possible credentials"
    return None


_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z0-9 ]*PRIVATE KEY-----|$)"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:@/]+:[^\s@/]+@"),
    re.compile(
        r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"
        r"(\s*[:=]\s*)(['\"])[^'\"\s]{8,}\3"
    ),
]
REDACTED = "[REDACTED]"


def contains_private_key(text: str) -> bool:
    return "PRIVATE KEY-----" in text


def redact(text: str) -> str:
    out = text
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 3:
            out = pattern.sub(lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}{REDACTED}{m.group(3)}", out)
        else:
            out = pattern.sub(REDACTED, out)
    return out
