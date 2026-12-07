#!/usr/bin/env python3
"""PreToolUse guard for auto mode.

Blocks two classes of command that auto mode would otherwise run unattended:
  1. anything touching .env (live secrets: Notion/Anthropic/Telegram keys, MT5 password)
  2. starting the Telegram bot, which is deliberately paused since 2026-08-13

Wired from .claude/settings.local.json -> hooks.PreToolUse (Bash|PowerShell).
Windows paths are normalised to forward slashes before matching, so
"D:\\MY\\Crypto\\AI agent\\.env" and "./.env" are caught by the same pattern.
"""
import json
import re
import sys

BACKSLASH = chr(92)

# .env but not .env.example / .env.sample
SECRET_FILE = re.compile("""(?:^|[/\\s"'=(])[.]env(?![.\\w])""")
SECRET_VARS = re.compile(
    "NOTION_API_KEY|ANTHROPIC_API_KEY|TELEGRAM_BOT_TOKEN|MT5_PASSWORD|MT5_LOGIN"
)
NETWORK = re.compile(
    r"\bcurl\b|\bwget\b|Invoke-WebRequest|Invoke-RestMethod|requests\.(post|put)",
    re.IGNORECASE,
)
BOT_START = re.compile(
    r"-m\s+src\.telegram_bot\.bot"
    r"|src/telegram_bot/bot\.py"
    r"|start_bot\.bat"
    r"|resume\.(?:ps1|bat)",
    re.IGNORECASE,
)

DENY_ENV = (
    "Команда обращается к .env — там живые секреты (Notion, Anthropic, Telegram, "
    "пароль MT5). Читай .env.example, а значения спроси у трейдера."
)
DENY_LEAK = (
    "Команда соединяет имя секрета с сетевым вызовом — похоже на утечку токена. "
    "Остановись и объясни трейдеру, что нужно."
)
ASK_BOT = (
    "Telegram-бот на паузе с 2026-08-13 (экономия токенов). "
    "Запуск только с явного согласия трейдера."
)


def decide(cmd):
    """Return (permissionDecision, reason) or None to stay out of the way."""
    norm = cmd.replace(BACKSLASH, "/")
    if SECRET_FILE.search(norm):
        return "deny", DENY_ENV
    if SECRET_VARS.search(norm) and NETWORK.search(norm):
        return "deny", DENY_LEAK
    if BOT_START.search(norm):
        return "ask", ASK_BOT
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # unparseable input must never break the session

    verdict = decide((payload.get("tool_input") or {}).get("command") or "")
    if verdict is None:
        sys.exit(0)

    decision, reason = verdict
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        },
        sys.stdout,
        ensure_ascii=False,
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
