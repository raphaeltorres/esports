from django import forms
from django.forms import ModelForm
from game.models import GameType
from bet.models import BetType
from market.models import MarketProfileSetting
from .models import *

STATUS_CHOICES = (
	(True, ("Active")),
	(False, ("Inactive"))
)

class MarketTypeForm(ModelForm):
	name = forms.CharField(label='Name', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	short_name = forms.CharField(label='Shortname', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	game_type = forms.ModelChoiceField(label='Game Type', required=True, queryset=GameType.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	bet_type = forms.ModelChoiceField(label='Bet Type', required=True, queryset=BetType.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	handicap_from = forms.ChoiceField(label='Handicap From', choices=HANDICAP_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
	handicap_to = forms.ChoiceField(label='Handicap To', choices=HANDICAP_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
	interval = forms.ChoiceField(label='Interval', choices=INTERVAL_OPTION, widget=forms.Select(attrs={'class':'form-control'}))
	status = forms.ChoiceField(label='Status', choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))
	
	class Meta:
		model = MarketType
		fields = ['name', 'short_name', 'game_type', 'bet_type', 'handicap_from', 'handicap_to', 'interval','status']