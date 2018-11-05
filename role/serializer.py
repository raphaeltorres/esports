from django.contrib.auth.models import User , Group , Permission
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.validators import UniqueValidator
from django.contrib.auth import authenticate
from rest_framework import serializers
from .models import *
from cass.models import *
from datetime import timedelta
import json

from django.conf import settings

class AuditLogsSerializer(serializers.BaseSerializer):
    id = serializers.CharField(source="bet_id")

    def to_representation(self, obj):
        data = []
        counter = 1
        for row in obj:
            data_changes = CassAuditChanges.objects.filter(audit_id=row['id'])
    
            data.append({
                'id' : counter,
                'activity' : row['activity'],
                'activity_type' : row['activity_type'],
                'activity_data' : json.loads(row['activity_data']),
                'user' : row['user'],
                'date_created' : str(row['date_created'].isoformat() + 'Z'),
                'data_changes' : [{
                    'field_name': rw['field_name'],
                    'old_value' : rw['old_value'],
                    'new_value' : rw['new_value']
                } for rw in data_changes]
            })

            counter = counter + 1
        return data

# class AuditLogsSerializer(serializers.ModelSerializer):

#     class Meta:
#         model = AuditLogs
#         fields = ('id',)

#     def to_representation(self, obj):
#         return {
#             'id' : obj.id,
#             'activity' : obj.activity,
#             'activity_type' : obj.activity_type,
#             'activity_data' : obj.activity_data,
#             'date_created' : obj.date_created.strftime("%m/%d/%Y %H:%M:%S"),
#             'user' : obj.user.username
#             # 'data_changes' : [{
#             #     'field_name' : row.field_name,
#             #     'old_value' : row.old_value,
#             #     'new_value' : row.new_value
#             # } for row in obj.audit_changes.all().order_by('id')]
#         }

class GroupSerializer(serializers.ModelSerializer):
    """
    GroupSerializer - used to retrieve , create and update group.
    """
    name = serializers.CharField(required=True, max_length=100, validators=[UniqueValidator(queryset=Group.objects.all())])
    permissions = serializers.PrimaryKeyRelatedField(required=False,many=True,queryset=Permission.objects.all())

    class Meta:
    	model = Group
    	fields = ('id','name','description','permissions', 'status')

    def create(self, validated_data):
        permissions = validated_data.pop('permissions', False)
        group = Group.objects.create(**validated_data)

        if permissions:
            group.permissions.set(permissions)
            validated_data['permissions'] = [row.id for row in permissions]

        audit = AuditLogs.esport_audit_logs(group.name, 'Create', 'Role', 'Role', validated_data)

        return group

    def update(self, instance, validated_data):
        permissions = validated_data.pop('permissions', False)

        instance.name = validated_data.get('name', instance.name)
        instance.description = validated_data.get('description', instance.description)
        instance.status = validated_data.get('status', instance.status)

        if permissions:
            instance.permissions.set(permissions)
        
        # validated_data['permissions'] = [row.id for row in permissions]
        audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Role', 'Role', validated_data)

        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()
        return instance

class AuthUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        exclude = ('first_name','last_name','email','is_superuser','user_permissions','last_login','date_joined')

    def to_representation(self,obj):
        group_id = ""
        group_name = ""

        for row in obj.groups.values():
            group_id = row.get('id')
            group_name = row.get('name')

        try:
            token = obj.auth_token.key
        except ObjectDoesNotExist:
            token = None

        return {
            'id' : obj.id,
            'username' : obj.username,
            'group_id' : group_id,
            'group_name' : group_name,
            # 'groups' : [{"id": row['id'], "name": row['name']} for row in obj.groups.values()],
            'user_permissions' : [row for row in obj.user_permissions.values()],
            'is_active' : obj.is_active,
            'token' : token,
            'name' : obj.first_name
        }


class UserPasswordSerializer(serializers.ModelSerializer):
    password = serializers.CharField(required=True)
   
    class Meta:
        model = User
        fields = ('id','password')
    
    def to_representation(self,obj):
        return {
            'message' : 'Password has been changed.'
        }

    def update(self, instance, validated_data):
        password = validated_data.pop('password',False)

        if password:
            instance.set_password(password)

        audit = AuditLogs.esport_audit_logs(instance.username, 'Update', 'User', 'User', validated_data)

        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()

        return instance


class UserSerializer(serializers.ModelSerializer):
    # email = serializers.EmailField(required=True)
    name = serializers.CharField(required=True)
    password = serializers.CharField(required=False)
    is_staff = serializers.BooleanField(required=False,default=True)
    is_active = serializers.BooleanField(required=False,default=True)
    groups = serializers.PrimaryKeyRelatedField(required=False, queryset=Group.objects.all())
   
    class Meta:
        model = User
        exclude = ('first_name','last_name','email','is_superuser','user_permissions','last_login','date_joined')
        #extra_kwargs = {'password': {'write_only': True , 'required': False }}
    
    def to_representation(self,obj):
        group_id = ""
        group_name = ""

        for row in obj.groups.values():
            group_id = row.get('id')
            group_name = row.get('name')

        try:
            token = obj.auth_token.key
        except ObjectDoesNotExist:
            token = None

        return {
            'id' : obj.id,
            'username' : obj.username,
            'group_id' : group_id,
            'group_name' : group_name,
            # 'groups' : [{"id": row['id'], "name": row['name']} for row in obj.groups.values()],
            'user_permissions' : [row for row in obj.user_permissions.values()],
            'is_active' : obj.is_active,
            # 'token' : token,
            'name' : obj.first_name
        }

    def create(self, validated_data):
        groups = validated_data.pop('groups', False)
        name = validated_data.pop('name', False)

        if name:
            validated_data['first_name'] = name

        user = User.objects.create(**validated_data)
        user.groups.add(groups)
        user.set_password(settings.DEFAULT_USER_PASSWORD)
        user.save()

        validated_data['groups'] = groups.id
        validated_data['name'] = name
        audit = AuditLogs.esport_audit_logs(user.username, 'Create', 'User', 'User', validated_data)

        return user

    def update(self, instance, validated_data):
        group = validated_data.pop('groups', False)

        instance.username = validated_data.get('username', instance.username)
        instance.first_name = validated_data.get('name', instance.first_name)
        instance.is_active = validated_data.get('is_active', instance.is_active)
        if group:
            instance.groups.clear()
            instance.groups.add(group)
            validated_data['groups'] = group.id

        audit = AuditLogs.esport_audit_logs(instance.username, 'Update', 'User', 'User', validated_data)

        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()

        return instance

    # Validation if email address already exist.
    def validate(self, validated_data):
        request = self.context['request']
        if request.method == 'POST':
            
            #email_exist = User.objects.filter(email__icontains=validated_data['email'])
            username_exist = User.objects.filter(username__icontains=validated_data['username'])

            if(username_exist.count() != 0):
                raise serializers.ValidationError({"username" : "A user with that username already exists."})
                   
        if request.method == 'PUT':
            if self.instance.username != validated_data['username']:
                username_exist = User.objects.filter(username__icontains=validated_data['username'])
                if(username_exist.count() != 0):
                    raise serializers.ValidationError({"username" : "A user with that username already exists."})

        return validated_data

class AuthSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True)

    def to_representation(self, obj):
        return {
            'id' : obj.id
        }

    