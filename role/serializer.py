from django.contrib.auth.models import User , Group , Permission
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth import authenticate
from rest_framework import serializers
from .models import *

class AuditLogsSerializer(serializers.ModelSerializer):

    class Meta:
        model = AuditLogs
        fields = ('id',)

    def to_representation(self, obj):
        return {
            'id' : obj.id,
            'activity' : obj.activity,
            'activity_type' : obj.activity_type,
            'activity_data' : obj.activity_data,
            'user' : obj.user.username,
            'data_changes' : [{
                'field_name' : row.field_name,
                'old_value' : row.old_value,
                'new_value' : row.new_value
            } for row in obj.audit_changes.all().order_by('id')]
        }


class GroupSerializer(serializers.ModelSerializer):
    """
    GroupSerializer - used to retrieve , create and update group.
    """
    name = serializers.CharField(required=True, max_length=100)
    permissions = serializers.PrimaryKeyRelatedField(required=False,many=True,queryset=Permission.objects.all())

    # Validation if group name already exist
    def validate_name(self, value):
        request = self.context['request']
        if request.method == 'POST':
            duplicate = Group.objects.filter(name=value)
            if(duplicate.count() != 0):
                raise serializers.ValidationError('Group name already exist.')
        
        if request.method == 'PUT':
            if self.instance.name != value:
                name_exist = Group.objects.filter(name__icontains=value)
                if(name_exist.count() != 0):
                    raise serializers.ValidationError('Group name already exist.')

        return value

    class Meta:
    	model = Group
    	fields = ('id','name','description','permissions', 'status')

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
            'token' : token,
            'name' : obj.first_name
        }

    def create(self, validated_data):
        groups = validated_data.pop('groups', False)
        name = validated_data.pop('name', False)

        if name:
            validated_data['first_name'] = name

        user = User.objects.create(**validated_data)
        user.groups.add(groups)
        user.set_password(validated_data['password'])
        user.save()

        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password',False)
        group = validated_data.pop('groups', False)

        instance.username = validated_data.get('username', instance.username)
        instance.first_name = validated_data.get('name', instance.first_name)
        instance.is_active = validated_data.get('is_active', instance.is_active)
        instance.groups.clear()
        instance.groups.add(group)

        if password:
            instance.set_password(password)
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

    