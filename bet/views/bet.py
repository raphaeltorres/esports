from django.shortcuts import render, HttpResponse, redirect, Http404, get_object_or_404
from django.views.generic.edit import UpdateView
from django.http import HttpResponseRedirect
from bet.models import *
from ..forms import BetTypeForm

def index(request):

    context = {
        'bet_type' : BetType.objects.all().order_by('id'),
        'category' : dict(CATEGORY_OPTIONS)
    }

    return render(request, 'bet/index.html', context)

def view(request, id):
    if request.method == 'POST':
        form = get_object_or_404(BetType, pk=id)
        form = BetTypeForm(request.POST or None, instance=form)
        
        # check whether it's valid:
        if form.is_valid():
            form = form.save(commit=False)
            form.save()

            BetOutcome.objects.filter(bet_type=id).delete()
            bet_type_outcome = request.POST.getlist('outcome')

            for item in bet_type_outcome:
                outcome_details = BetOutcomeDetail.objects.get(pk=item)
                BetOutcome.objects.create(bet_type=form, bet_outcome_details=outcome_details)

            return HttpResponseRedirect('/bettype/')
    else:
        try:
            bettype = BetType.objects.get(pk=id)

            bet_type_outcome = [row.bet_outcome_details_id for row in bettype.betoutcome_set.filter(selected=True)]
           
            initial = {
                'name' : bettype.name,
                'short_name' : bettype.short_name,
                'category' : bettype.category,
                'result_type' : bettype.result_type,
                'settle_rule': bettype.settle_rule,
                'status': bettype.status,
                'allow_handicap' : bettype.allow_handicap

            }

            form = BetTypeForm(initial=initial)

            context = {
                'form': form,
                'selected_outcome' : BetOutcomeDetail.objects.all().order_by('id'), 
                'outcome_values' : bet_type_outcome
            }

            return render(request, 'bet/create.html', context)
        except BetType.DoesNotExist:
            return HttpResponseRedirect('/bettype/')

def create(request):
    # if this is a POST request we need to process the form data
    if request.method == 'POST':

        data = request.POST
        bet_type_outcome = request.POST.getlist('outcome')

        form = BetTypeForm(data)
        # check whether it's valid:
        if form.is_valid():         
            bettype = form.save(commit=False)
            bettype.save()

            for item in bet_type_outcome:
                outcome_details = BetOutcomeDetail.objects.get(pk=item)
                BetOutcome.objects.create(bet_type=bettype, bet_outcome_details=outcome_details)

            return HttpResponseRedirect('/bettype/')
    else:
        form = BetTypeForm()

    return render(request, 'bet/create.html', {'form': form , 
        'selected_outcome' : BetOutcomeDetail.objects.all().order_by('id'),
        'outcome_values' : []})