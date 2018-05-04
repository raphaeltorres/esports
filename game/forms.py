from django import forms
from django.forms import ModelForm
from .models import *

STATUS_CHOICES = (
	(True, ("Active")),
	(False, ("Inactive"))
)

class GameProfileForm(ModelForm):
    game_profile_name = forms.CharField(required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
    description = forms.CharField(required=False, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
    game_type = forms.ModelChoiceField(required=True, queryset=GameType.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
    status = forms.ChoiceField(choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))

    class Meta:
    	model = GameProfile
    	fields = ['game_profile_name', 'description', 'game_type','status']