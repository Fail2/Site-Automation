from automation.models import TestResult


async def record_result(
    *,
    site_name: str,
    url: str,
    passed: bool,
    comment: str,
) -> None:
    await TestResult.objects.acreate(
        site_name=site_name,
        url=url,
        passed=passed,
        comment=comment,
    )
