from automation.services.result_service import record_result


class CriticalCheckFailed(Exception):
    pass


class Validator:
    def __init__(self, site_name: str) -> None:
        self.site_name = site_name
        self.has_failures: bool = False

    async def check(
        self,
        *,
        name: str,
        url: str,
        passed: bool,
        expected: object,
        actual: object,
        critical: bool = False,
    ) -> bool:
        comment = f"{name}: Expected {expected!r}, " f"observed {actual!r}."

        await record_result(
            site_name=self.site_name,
            url=url,
            passed=passed,
            comment=comment,
        )

        if not passed:
            self.has_failures = True

            if critical:
                raise CriticalCheckFailed(comment)

        return passed
