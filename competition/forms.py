from django import forms
from django.forms import ModelForm
from game.models import GameType, GameProfile
from market.models import MarketProfileSetting
from .models import *

STATUS_CHOICES = (
	(True, ("Active")),
	(False, ("Inactive"))
)

class DateInput(forms.DateInput):
    input_type = 'date'

class CompetitionForm(ModelForm):
	game_type = forms.ModelChoiceField(label='Game', required=True, queryset=GameType.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	name = forms.CharField(label='Name', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	short_name = forms.CharField(label='Shortname', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	game_profile = forms.ModelChoiceField(label='Game Profile', required=True, queryset=GameProfile.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	market_profile = forms.ModelChoiceField(label='Market Setting Profile', required=True, queryset=MarketProfileSetting.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	status = forms.ChoiceField(label='Status', choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))
	
	class Meta:
		model = Competition
		fields = ['name', 'short_name', 'game_type', 'game_profile', 'market_profile','status','start_date', 'end_date', 'order_number','combo_bet']
		widgets = {
            'start_date': DateInput(),
            'end_date' : DateInput()
        }

class EventForm(ModelForm):
	name = forms.CharField(label='Name', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	competition = forms.ModelChoiceField(label='Competition', required=True, queryset=Competition.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	participant_type = forms.ChoiceField(label='Participant Type', choices=TEAM_PLAYER_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
	home = forms.ModelChoiceField(label='Home', required=True, queryset=Participant.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	away = forms.ModelChoiceField(label='Away', required=True, queryset=Participant.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	description = forms.CharField(label='Event Description', max_length=100, widget=forms.Textarea(attrs={'class':'form-control'}))
	status = forms.ChoiceField(label='Status', choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))
	ground_type = forms.ChoiceField(label='Ground Type', choices=GROUND_TYPE_OPTION, widget=forms.Select(attrs={'class':'form-control'}))

	class Meta:
		model = Event
		fields = ['name', 'competition','participant_type','home','away', 'description', 'in_play','auto_pause','event_date','event_closed_date','order_number','status']
		widgets = {
            'event_date': DateInput(),
            'event_closed_date' : DateInput()
        }

class ParticipantForm(ModelForm):
	game_type = forms.ModelChoiceField(label='Game', required=True, queryset=GameType.objects.all(), widget=forms.Select(attrs={'class':'form-control'}))
	name = forms.CharField(label='Name', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	short_name = forms.CharField(label='Shortname', required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
	participant_type = forms.ChoiceField(label='Participant Type', choices=TEAM_PLAYER_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
	status = forms.ChoiceField(label='Status', choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))

	class Meta:
		model = Participant
		fields = ['game_type', 'name', 'short_name', 'participant_type', 'status']

