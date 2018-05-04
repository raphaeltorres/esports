from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from competition.models import *
from ..forms import ParticipantForm

def index(request):

    context = {
        'participant' : Participant.objects.all().order_by('id')
    }

    return render(request, 'participant/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(Participant, pk=id)
        form = ParticipantForm(request.POST or None, instance=form)
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()
            return HttpResponseRedirect('/participant/')
    else:
        try:
            participant = Participant.objects.get(pk=id)

            data = {
                'game_type' : participant.game_type.id ,
                'name' : participant.name,
                'short_name' : participant.short_name,
                'participant_type' : participant.participant_type,
                'status' : participant.status
            }

            form = ParticipantForm(initial=data)

            return render(request, 'participant/create.html',  {'form': form })
        except Participant.DoesNotExist:
            return HttpResponseRedirect('/participant/')

def create(request):
	# if this is a POST request we need to process the form data
    if request.method == 'POST':
        form = ParticipantForm(request.POST)
        
        # check whether it's valid:
        if form.is_valid():
        	participant = form.save(commit=False)
        	participant.save()
        	return HttpResponseRedirect('/participant/')
    else:
        form = ParticipantForm()

    return render(request, 'participant/create.html', {'form': form })