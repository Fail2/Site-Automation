from django.db import models


class TestResult(models.Model):
    site_name = models.CharField(max_length=255)
    url = models.URLField(max_length=2048)
    passed = models.BooleanField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"{self.site_name} - {status}"
