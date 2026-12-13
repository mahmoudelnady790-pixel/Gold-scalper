"""Repository guards: no secrets, no prohibited money-management patterns."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE_EXT = {".mq5", ".mqh", ".py", ".json", ".ini", ".cfg", ".toml"}
SELF = Path(__file__).resolve()


def code_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in CODE_EXT and ".git" not in p.parts and p.resolve() != SELF:
            yield p


SECRET_PATTERNS = [
    re.compile(r"(?i)\bpassword\s*[:=]\s*[\"'][^\"']+[\"']"),
    re.compile(r"(?i)\bpasswd\s*[:=]"),
    re.compile(r"(?i)mt5\.login\s*\("),
    re.compile(r"(?i)\bapi[_-]?key\s*[:=]\s*[\"'][^\"']+[\"']"),
]

# R4: volume must never depend on past losses
PROHIBITED_PATTERNS = [
    re.compile(r"(?i)martingale"),
    re.compile(r"(?i)lot_?multiplier"),
    re.compile(r"(?i)recovery_?(lot|factor|multiplier)"),
    re.compile(r"(?i)grid_?(step|levels?)"),
]


def test_no_secrets_in_repo():
    hits = []
    for p in code_files():
        text = p.read_text(encoding="utf-8", errors="ignore")
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                hits.append(f"{p.relative_to(ROOT)}: {pat.pattern}")
    assert not hits, hits


def test_no_prohibited_money_management():
    hits = []
    for p in code_files():
        text = p.read_text(encoding="utf-8", errors="ignore")
        for pat in PROHIBITED_PATTERNS:
            if pat.search(text):
                hits.append(f"{p.relative_to(ROOT)}: {pat.pattern}")
    assert not hits, hits


def test_real_config_not_tracked():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "config/config.json" in gi
    assert ".env" in gi
