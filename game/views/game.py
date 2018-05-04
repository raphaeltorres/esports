from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from game.models import GameType, GameProfile
from ..forms import GameProfileForm

# Create your views here.
def dashboard(request):
	return render(request, 'dashboard.html')

def index(request):

    context = {
        'game_profile' : GameProfile.objects.all().order_by('id')
    }

    return render(request, 'game/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(GameProfile, pk=id)
        form = GameProfileForm(request.POST or None, instance=form)
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()
            return HttpResponseRedirect('/game-profile/')
    else:
        try:
            game_profile = GameProfile.objects.get(pk=id)

            data = {
                'game_type' : game_profile.game_type.id ,
                'game_profile_name' : game_profile.game_profile_name,
                'description' : game_profile.description,
                'status' : game_profile.status

            }

            form = GameProfileForm(initial=data)

            context = {'game_profile' : game_profile, 'form': form }
            return render(request, 'game/create.html', context)
        except GameProfile.DoesNotExist:
            return HttpResponseRedirect('/game-profile/')

def create(request):
	# if this is a POST request we need to process the form data
    if request.method == 'POST':
        form = GameProfileForm(request.POST)
        
        # check whether it's valid:
        if form.is_valid():
        	game_profile = form.save(commit=False)
        	game_profile.save()
        	return HttpResponseRedirect('/game-profile/')
    else:
        form = GameProfileForm()

    return render(request, 'game/create.html', {'form': form })