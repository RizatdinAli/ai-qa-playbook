import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bug_lint  # noqa: E402


VALID = """\
# BUG-001 — Неверный срок блокировки

| Поле | Значение |
|---|---|
| Severity | Medium |
| Priority | High |
| Окружение | Учебный стенд, Chromium |

## Предусловия

Пользователь вышел из системы.

## Шаги воспроизведения

1. Ввести неверный пароль пять раз.
2. Проверить время блокировки.

## Ожидаемый результат

Блокировка 15 минут.

## Фактический результат

Блокировка 24 часа.

## Evidence

Скриншот приложен.
"""


class BugLintTests(unittest.TestCase):
    def test_example_passes(self):
        errors, warnings = bug_lint.lint_file(ROOT / "examples" / "bug-report-example.md")
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_valid_minimal_report_passes(self):
        errors, warnings = bug_lint.lint_text(VALID)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_missing_fields_are_reported(self):
        errors, _ = bug_lint.lint_text("# BUG-002 — Ошибка\n\nТекст без разделов.")
        joined = "\n".join(errors)
        self.assertIn("Severity", joined)
        self.assertIn("Фактический результат", joined)

    def test_invalid_severity_is_reported(self):
        broken = VALID.replace("| Severity | Medium |", "| Severity | Очень страшно |")
        errors, _ = bug_lint.lint_text(broken)
        self.assertTrue(any(error.startswith("Severity:") for error in errors))

    def test_steps_must_be_numbered(self):
        broken = VALID.replace(
            "1. Ввести неверный пароль пять раз.\n2. Проверить время блокировки.",
            "Ввести пароль и проверить блокировку.",
        )
        errors, _ = bug_lint.lint_text(broken)
        self.assertTrue(any("нумерованный" in error for error in errors))

    def test_placeholders_produce_warning(self):
        warnings_text = VALID.replace("Блокировка 24 часа.", "Блокировка {{срок}}.")
        errors, warnings = bug_lint.lint_text(warnings_text)
        self.assertEqual(errors, [])
        self.assertTrue(any("плейсхолдеры" in warning for warning in warnings))


if __name__ == "__main__":
    unittest.main()
