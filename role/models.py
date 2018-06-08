from django.db import models
from django.contrib.auth.models import User
from django_mysql.models import JSONField
from django_currentuser.middleware import (get_current_user, get_current_authenticated_user)
from django_currentuser.db.models import CurrentUserField
# Create your models here.

class AuditLogs(models.Model):
	id = models.AutoField(primary_key=True)
	activity = models.CharField(blank=True, help_text='Action of the logs.', max_length=50, null=True)
	activity_type = models.CharField(blank=True, help_text='Action of the logs.', max_length=50, null=True)
	activity_data = JSONField(default=dict, blank=True, null=True, help_text="Data")
	user = CurrentUserField()
	date_created = models.DateTimeField(auto_now_add=True, help_text='Date the record was created')

	class Meta:
		db_table = "audit_log"

	def __str__(self):
		return '{}-{}'.format(self.activity, self.user.username)

	def esport_audit_logs(name, action, activity, activity_type, activity_data):
		audit = AuditLogs()
		audit.activity = '{} {} {}'.format(action, activity, name)
		audit.activity_type = activity_type
		audit.activity_data = activity_data
		audit.save()

		return audit

class AuditChanges(models.Model):
	id = models.AutoField(primary_key=True)
	log = models.ForeignKey(AuditLogs,on_delete=models.CASCADE, related_name='audit_changes', help_text='Audit Logs')
	field_name = models.CharField(blank=True, help_text='Field name', max_length=50, null=True)
	old_value = models.CharField(blank=True, help_text='Old value', max_length=200, null=True)
	new_value = models.CharField(blank=True, help_text='New value', max_length=200, null=True)
	date_created = models.DateTimeField(auto_now_add=True, help_text='Date the record was created')

	class Meta:
		db_table = "audit_changes"

	def __str__(self):
		return '{}-{}'.format(self.log.activity, self.field_name)

	def data_changes(log, field_name, old_value, new_value):
		audit_changes = AuditChanges(
			log=log,
			field_name=field_name,
			old_value=old_value,
			new_value=new_value)
		audit_changes.save()

		return audit_changes