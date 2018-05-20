from django.contrib.auth.models import User , Group , Permission
from django.contrib.auth import authenticate
from rest_framework import serializers

class GroupSerializer(serializers.ModelSerializer):
    """
    GroupSerializer - used to retrieve , create and update group.
    """
    name = serializers.CharField(required=False, max_length=100)
    permissions = serializers.PrimaryKeyRelatedField(required=False,many=True,queryset=Permission.objects.all())

    # Validation if group name already exist
    def validate_name(self, value):
        duplicate = Group.objects.filter(name=value)
        if(duplicate.count() != 0):
            raise serializers.ValidationError("Group name already exist.")
        return value

    class Meta:
    	model = Group
    	fields = ('id','name','permissions')

class UserSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=False)
    is_staff = serializers.BooleanField(required=False,default=True)
    is_active = serializers.BooleanField(required=False,default=True)
   
    class Meta:
        model = User
        exclude = ('is_superuser','user_permissions','last_login','date_joined')
        #extra_kwargs = {'password': {'write_only': True , 'required': False }}
    
    def to_representation(self,obj):
    	return {
            'id' : obj.id,
            'username' : obj.username,
            'email' : obj.email,
            'groups' : [row['name'] for row in obj.groups.values()],
            'user_permissions' : [row for row in obj.user_permissions.values()],
            'is_active' : obj.is_active,
            'token' : obj.auth_token.key
        }

    # Validation if email address already exist.
    def validate(self, validated_data):
        request = self.context['request']
        if request.method == 'POST':
            
            email_exist = User.objects.filter(email__icontains=validated_data['email'])
            username_exist = User.objects.filter(username__icontains=validated_data['username'])

            if(email_exist.count() != 0):
                raise serializers.ValidationError({"email" : "Email already exist. Please try a different email address."})

            if(username_exist.count() != 0):
                raise serializers.ValidationError({"username" : "A user with that username already exists."})
                   
        if request.method == 'PUT':
            path_info = request.META['PATH_INFO'][0:-1]
            pk = path_info.split('/',)[-1]

            user = User.objects.get(pk=pk)
            if user.email != validated_data['email']:
                email_exist = User.objects.filter(email__icontains=validated_data['email'])
                if(email_exist.count() != 0):
                    raise serializers.ValidationError({"email" : "Email already exist. Please try a different email address."})

            if validated_data['username']:
                if user.username != validated_data['username']:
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

    