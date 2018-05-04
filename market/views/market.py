from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from market.models import *
from ..forms import MarketTypeForm

def index(request):

    context = {
        'market' : MarketType.objects.all().order_by('id')
    }

    return render(request, 'market/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(MarketType, pk=id)
        form = MarketTypeForm(request.POST or None, instance=form)
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()
            return HttpResponseRedirect('/market-type/')
    else:
        try:
            market = MarketType.objects.get(pk=id)

            data = {
                'game_type' : market.game_type.id ,
                'name' : market.name,
                'short_name' : market.short_name,
                'bet_type' : market.bet_type,
                'handicap_from' : market.handicap_from,
                'handicap_to' : market.handicap_to,
                'interval' : market.interval,
                'status' : market.status
            }

            form = MarketTypeForm(initial=data)

            return render(request, 'market/create.html',  {'form': form })
        except MarketType.DoesNotExist:
            return HttpResponseRedirect('/market-type/')

def create(request):
	# if this is a POST request we need to process the form data
    if request.method == 'POST':
        form = MarketTypeForm(request.POST)
        
        # check whether it's valid:
        if form.is_valid():
        	participant = form.save(commit=False)
        	participant.save()
        	return HttpResponseRedirect('/market-type/')
    else:
        form = MarketTypeForm()

    return render(request, 'market/create.html', {'form': form })