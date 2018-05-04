from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from competition.models import *
from ..forms import CompetitionForm

def index(request):

    context = {
        'competition' : Competition.objects.all().order_by('id')
    }

    return render(request, 'competition/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(Competition, pk=id)
        form = CompetitionForm(request.POST or None, instance=form)
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()
            return HttpResponseRedirect('/competition/')
    else:
        try:
            competition = Competition.objects.get(pk=id)

            data = {
                'game_type' : competition.game_type.id ,
                'name' : competition.name,
                'short_name' : competition.short_name,
                'game_profile' : competition.game_profile.id,
                'start_date' : competition.start_date,
                'end_date' : competition.end_date,
                'order_number' : competition.order_number,
                'combo_bet' : competition.combo_bet,
                'status' : competition.status,
                'market_profile' : competition.market_profile
            }

            form = CompetitionForm(initial=data)

            return render(request, 'competition/create.html',  {'form': form })
        except Competition.DoesNotExist:
            return HttpResponseRedirect('/competition/')

def create(request):
	# if this is a POST request we need to process the form data
    if request.method == 'POST':
        form = CompetitionForm(request.POST)
        
        # check whether it's valid:
        if form.is_valid():
        	participant = form.save(commit=False)
        	participant.save()
        	return HttpResponseRedirect('/competition/')
    else:
        form = CompetitionForm()

    return render(request, 'competition/create.html', {'form': form })