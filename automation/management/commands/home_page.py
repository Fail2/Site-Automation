import asyncio
from importlib import import_module

from django.core.management.base import (
    BaseCommand,
    CommandError,
    CommandParser,
)
from django.db import DatabaseError

TEST_MODULES = {
    "example_test.py": "automation.tests.example_test",
}


class Command(BaseCommand):
    help = "Execute a property search automation suite."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--test_name",
            type=str,
            required=True,
            choices=tuple(TEST_MODULES),
            help="Name of the automation test module.",
        )

    def handle(
        self,
        *args: object,
        test_name: str,
        **options: object,
    ) -> None:
        module_path = TEST_MODULES.get(test_name)

        if module_path is None:
            raise CommandError(f"Unknown test: {test_name}")

        module = import_module(module_path)

        self.stdout.write(f"Running {test_name}...")

        try:
            passed = asyncio.run(module.run())

        except DatabaseError as error:
            raise CommandError(f"Could not persist test results: {error}") from error

        if not passed:
            raise CommandError("Automation completed with failures.")

        self.stdout.write(self.style.SUCCESS("Automation completed successfully."))
