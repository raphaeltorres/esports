from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from competition.models import *
from ..forms import EventForm

def index(request):

    context = {
        'event' : Event.objects.all().order_by('id')
    }

    return render(request, 'event/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(Event, pk=id)
        form = EventForm(request.POST or None, instance=form)
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()
            return HttpResponseRedirect('/event/')
    else:
        try:
            event = Event.objects.get(pk=id)

            data = {
                'name' : event.name,
                'competition' : event.competition,
                'participant_type' : event.participant_type,
                'home' : event.home,
                'away' : event.away,
                'description' : event.description,
                'in_play' : event.in_play,
                'auto_pause' : event.auto_pause,
                'event_date' : event.event_date,
                'event_closed_date' : event.event_closed_date,
                'ground_type' : event.ground_type,
                'order_number' : event.order_number,
                'status' : event.status
            }

            form = EventForm(initial=data)

            return render(request, 'event/create.html',  {'form': form })
        except Competition.DoesNotExist:
            return HttpResponseRedirect('/event/')

def create(request):
	# if this is a POST request we need to process the form data
    if request.method == 'POST':
        form = EventForm(request.POST)
        
        # check whether it's valid:
        if form.is_valid():
        	participant = form.save(commit=False)
        	participant.save()
        	return HttpResponseRedirect('/event/')
    else:
        form = EventForm()

    return render(request, 'event/create.html', {'form': form })