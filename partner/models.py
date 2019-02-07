import uuid
from django.contrib.auth.models import User
from hashid_field import HashidField, HashidAutoField
from django.db import models
from competition.models import Odds
from django_model_changes import ChangesMixin
from django.dispatch import receiver
from transaction.models import *
# Create your models here.

CURRENCY_OPTIONS = (
    ('RMB', 'RMB'),
)

ROYALTY_SETTINGS = (
    ('Basic Tier', 'Basic Tier'),
)

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)

SETTLEMENT_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('settled','settled'),
)

RESULT_OPTION = (
    ('win','win'),
    ('loss','loss')
)

CHANNEL_OPTION = (
    ('mobile','mobile'),
    ('wap','wap'),
    ('web','web')
)

LOG_TYPE = (
    ('IN','IN'),
    ('OUT','OUT')
)

class Currency(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    currency_name = models.CharField(max_length=255, unique=True, help_text="Name of the currency.")
    currency_code = models.CharField(max_length=3, unique=True, help_text="Currency code.")
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "currency"

    def __str__(self):
        return '{}-{}'.format(self.currency_name, self.currency_code)

class Partner(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True, help_text="Name of the partner")
    partner_code = models.CharField(max_length=255, unique=True, help_text="Partner code")
    url = models.CharField(max_length=100, null=True, blank=True, help_text="URL / Website of the partner.")
    currency = models.CharField(max_length=5, db_index=True, choices=CURRENCY_OPTIONS, help_text="Currency of the partner.")
    royalty_settings = models.CharField(max_length=20, db_index=True, choices=ROYALTY_SETTINGS, help_text="Royalty settings of the partner.")
    status = models.BooleanField(default=False)
    exchange_rate = models.FloatField(default=1.0, null=True, blank=True, help_text="Partner Exchange Rate")
    auth_token = models.UUIDField(default=uuid.uuid4, db_index=True, editable=True, help_text="Partners Auth Token")
    callback = models.CharField(max_length=255, null=True, blank=True, help_text="Call back url of the partner.")
    virtual = models.BooleanField(default=False)

    class Meta:
    	db_table = "partner"

    def __str__(self):
    	return '{}'.format(self.name)

class AccountCategory(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    category_name = models.CharField(max_length=255, help_text="Category name")
    color_code = models.CharField(max_length=50, null=True, blank=True, help_text="Category color code.")
    multiplier = models.FloatField(default=0.0, null=True, blank=True, help_text="Multiplier value")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
    
    class Meta:
        db_table = "account_category"

    def __str__(self):
        return '{}'.format(self.category_name)

class PartnerAccount(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    partner_account = models.ForeignKey(Partner, db_index=True, on_delete=models.CASCADE, related_name="partner_accounts", help_text="")
    member_code = models.CharField(max_length=255, help_text="Partners user member code.")
    category = models.ForeignKey(AccountCategory, db_index=True, null=True, blank=True, on_delete=models.CASCADE, related_name="partner_category", help_text="")
    remarks = models.CharField(max_length=255, null=True, blank=True, help_text="Partners user member code.")
    status = models.BooleanField(default=True, help_text="Active / Inactive status.")
    token = models.CharField(max_length=255, null=True, blank=True)
    freeze = models.BooleanField(default=False)
    max_ticket_count = models.IntegerField(null=True, blank=True, help_text="Max ticket count.")
    bet_amount_pause = models.FloatField(default=None, null=True, blank=True, help_text="Bet amount pause")
    registered_ip_address = models.GenericIPAddressField(protocol='both', unpack_ipv4=True, default="0.0.0.0")
    limit_amount_per_event = models.FloatField(default=None, null=True, blank=True, help_text="Limit amount per event.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "partner_account"
        unique_together = ["partner_account", "member_code"]

    def __str__(self):
        return '{} {}'.format(self.partner_account.partner_code, self.member_code)

    @property
    def wallet_balance(self):
        wallet_balance = self.balance_partner_account
        return round(sum(wallet_balance.values_list('balance',flat=True)),2)

@receiver(models.signals.post_save, sender=PartnerAccount)
def partner_account_category(sender, instance, created, *args, **kwargs):
    if created:
        if not instance.category:
            instance.category = AccountCategory.objects.get(pk=1)
            instance.save()

class PartnerAccountFavourite(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    member = models.ForeignKey(PartnerAccount, db_index=True, on_delete=models.CASCADE, related_name="member_favourite")
    member_code = models.CharField(max_length=50, null=True, blank=True, help_text="Partner member code.")
    partner_id = models.IntegerField(help_text="Partner id", null=True, blank=True)
    odds_id = models.ForeignKey(Odds, on_delete=models.CASCADE, related_name="partner_odds_favourite", help_text="Odds Bets")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "partner_account_favourite" 

class PartnerMemberLog(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    token = models.CharField(max_length=255, help_text="Partners token.")
    member_code = models.CharField(max_length=255, help_text="Partners user member code.")
    partner_id = models.IntegerField(help_text="Partner id")
    channel = models.CharField(default="web", max_length=20, db_index=True, choices=CHANNEL_OPTION, help_text="Channel")
    ip_address = models.GenericIPAddressField(protocol='both', unpack_ipv4=True, default="0.0.0.0")
    log_type = models.CharField(max_length=20, db_index=True, choices=LOG_TYPE, help_text="Log type.")
    log_datetime = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "partner_member_log"

class PartnerToken(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    partner_account = models.ForeignKey(PartnerAccount, db_index=True, on_delete=models.CASCADE, related_name="partner_account_token", help_text="Partner Account Token")
    token = models.UUIDField(default=uuid.uuid4, editable=False)
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "partner_token"

    def __str__(self):
        return '{}'.format(self.token)

@receiver(models.signals.post_save, sender=PartnerToken)
def partner_account_token(sender, instance, created, *args, **kwargs):
    if created:
        instance.partner_account.token = instance.token
        instance.partner_account.save()

class PartnerAccountSetting(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    partner_account = models.OneToOneField(PartnerAccount, db_index=True, on_delete=models.CASCADE, related_name="partner_account_setting", help_text="Partner Account Settings")
    currency = models.ForeignKey(Currency, db_index=True, to_field="currency_code", related_name='account_setting_currency', on_delete=models.CASCADE, help_text="Account settings currency")
    max_stake = models.FloatField()
    max_bet_event = models.FloatField()
    max_stake_combo = models.FloatField()
    max_bet_combo_event = models.FloatField()
    company_bet_factor = models.BooleanField(default=True)
    percentage = models.FloatField()
    status = models.BooleanField(default=True, help_text="Active / Inactive status.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "partner_account_setting"

    def __str__(self):
        return '{}'.format(self.partner_account.member_code)

class Bets(ChangesMixin, models.Model):
    bet_id = HashidAutoField(primary_key=True)
    bet_selection_type = models.CharField(max_length=50, help_text="Bet Selection type.")
    partner_account = models.ForeignKey(PartnerAccount, related_name="account_bets", help_text="Account Bets", on_delete=models.CASCADE)
    odds_id = models.ForeignKey(Odds, on_delete=models.CASCADE, related_name="odd_bets", help_text="Odds Bets")
    ip_address = models.GenericIPAddressField(protocol='both', unpack_ipv4=False)
    country = models.CharField(max_length=3, null=True, blank=True, default="PH", help_text="Country where the bet came from.")
    odds = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
    bet_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
    status = models.CharField(default="confirmed", max_length=20, db_index=True, choices=BET_OPTION_STATUS, help_text="Currency of the partner.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "bets"

    def __str__(self):
        return '{}'.format(self.bet_id)

    @property
    def potential_winning(self):
        potential_winning = 0

        if self.odds > 0:
            potential_winning = (float(self.bet_amount) * float(self.odds))

        if self.odds < 0:
            potential_winning = round(abs(float(self.bet_amount) / float(self.odds)),2)

        return potential_winning

@receiver(models.signals.post_save, sender=Bets)
def deduct_post_save(sender, instance, created, *args, **kwargs):
    if created:
        transaction = Transaction.objects.create(**{
            'operator_id' : instance.partner_account.partner_account.id,
            'member' : instance.partner_account,
            'transaction_type' : 'bet',
            'description' : 'Bet placement',
            'currency' : 'RMB',
            'amount' : instance.bet_amount,
            'reference_no' : instance.bet_id.hashid,
            'odd' : instance.odds_id,
            'bet' : instance
        })

        balance_param = {
            "transaction_id": transaction,
            "member": instance.partner_account,
            "operator_id": instance.partner_account.partner_account.id,
            "currency": 'RMB',
            "balance": instance.bet_amount * -1
        }
       
        balance = Balance.objects.create(**balance_param)
    print('deduct_post_save')

class BetSettlement(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    bet = models.OneToOneField(Bets,on_delete=models.CASCADE, related_name='bet_settlement')
    result = models.CharField(default='result', max_length=10, db_index=True, choices=RESULT_OPTION, help_text="Bet settlement result")
    status = models.CharField(default="confirmed", max_length=20, db_index=True, choices=SETTLEMENT_OPTION_STATUS, help_text="Currency of the partner.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

    class Meta:
        db_table = "bet_settlement"

    def __str__(self):
        return '{} - {}'.format(self.bet, self.result.upper())

class TokenExpiry(ChangesMixin, models.Model):
     id = models.AutoField(primary_key=True)
     token_key = models.ForeignKey('authtoken.Token', db_index=True, to_field="key", related_name="token_expiry", help_text="Token", on_delete=models.CASCADE)
     expiry_date = models.DateTimeField(help_text="Date time the token will expire")
     date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")

     class Meta:
        db_table = "authtoken_token_expiry"
        get_latest_by = 'id'
     
     def __str__(self):
        return '{}-{}'.format(self.token_key, self.expiry_date)
        
class Notifications(ChangesMixin, models.Model):
     id = models.AutoField(primary_key=True)
     content = models.TextField()
     notification_datetime = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date closed of the event")
    
     class Meta:
        db_table = "notifications"
        get_latest_by = 'id'
     
     def __str__(self):
        return '{}-{}'.format(self.id, self.content)