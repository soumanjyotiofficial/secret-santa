from django.db import models


class Corporate_DB(models.Model):
    """Company/department directory. Imported in admin from compay_db.csv / .xlsx."""

    company_name = models.CharField(max_length=200)
    department_name = models.CharField(max_length=200)

    def __str__(self):
        return f"{self.company_name} – {self.department_name}"


class ChatMessage(models.Model):
    """One message in the anonymous chat between a Secret Santa and their giftee.

    A thread is identified by the santa's EventMember: the santa writes with
    from_santa=True, the giftee replies with from_santa=False. The giftee never
    learns who the santa is.
    """

    santa = models.ForeignKey("events.EventMember", on_delete=models.CASCADE, related_name="santa_messages")
    from_santa = models.BooleanField()
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{'santa' if self.from_santa else 'giftee'}: {self.text[:40]}"
