from django.contrib.auth.models import User
from django.db import models

CURRENCY_OPTIONS = (
    ('RMB', 'RMB'),
)

ROYALTY_SETTINGS = (
    ('B', 'Basic Tier'),
)

# Create your models here.
class Partner(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.OneToOneField(User,related_name="user_partner", on_delete=models.CASCADE, help_text="User who owned the account.")
    name = models.CharField(max_length=50, unique=True, help_text="Name of the partner")
    partner_code = models.CharField(max_length=50, unique=True, help_text="Partner code")
    url = models.CharField(max_length=100, null=True, blank=True, help_text="URL / Website of the partner.")
    currency = models.CharField(max_length=5, db_index=True, choices=CURRENCY_OPTIONS, help_text="Currency of the partner.")
    royalty_settings = models.CharField(max_length=5, db_index=True, choices=ROYALTY_SETTINGS, help_text="Royalty settings of the partner.")
    status = models.BooleanField(default=False)

    class Meta:
    	db_table = "partner"

    def __str__(self):
    	return '{}'.format(self.name)