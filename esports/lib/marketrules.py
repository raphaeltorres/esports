

def validate_odds(obj, o):
	errors = {}
	if obj.odds != o.odds[obj.bet_selection_type]:
		new_odds = o.odds[obj.bet_selection_type]
		errors.update({"errors":{
                'malay_odds' : o.odds[obj.bet_selection_type],
                'new_odds': [round((1+(1/abs(new_odds)))*100/100,2) if new_odds < 0 else round(((1+new_odds)*100)/100,2)]
            }})

	return errors