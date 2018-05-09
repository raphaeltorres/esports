from django import forms
from django.forms import ModelForm
from .models import *

STATUS_CHOICES = (
	(True, ("Active")),
	(False, ("Inactive"))
)

HANDICAP_OPTIONS = (
    (False, 'NA'),
    (True, 'Yes')
)

class BetTypeForm(ModelForm):
    name = forms.CharField(required=True, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
    short_name = forms.CharField(required=False, max_length=50, widget=forms.TextInput(attrs={'class':'form-control'}))
    category = forms.ChoiceField(choices=CATEGORY_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
    result_type = forms.ChoiceField(choices=RESULT_TYPE_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
    settle_rule = forms.ChoiceField(choices=RESULT_TYPE_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))
    status = forms.ChoiceField(choices=STATUS_CHOICES, widget=forms.Select(attrs={'class':'form-control'}))
    allow_handicap = forms.ChoiceField(choices=HANDICAP_OPTIONS, widget=forms.Select(attrs={'class':'form-control'}))

    class Meta:
    	model = BetType
    	fields = ['name', 'short_name', 'category','result_type', 'settle_rule','status', 'allow_handicap','allow_swap', 'auto_pause']

    def __init__(self, *args, **kwargs):
        super(BetTypeForm, self).__init__(*args, **kwargs)
        # self.fields['bet_type_outcome'] = forms.ModelChoiceField(queryset=BetOutcomeDetail.objects.all())