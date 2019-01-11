from marshmallow import Schema, fields


SOURCE_COMPETITION_CREATED = 'source_competition_created'
SOURCE_PARTICIPANT_CREATED = 'source_participant_created'
SOURCE_EVENT_CREATED = 'source_event_created'


class Participant(Schema):
    name = fields.Str()
    short_name = fields.Str(required=False, allow_none=True)
    game_type_id = fields.Integer()
    participant_type = fields.Str()
    status = fields.Boolean(default=True)
    source = fields.Str(required=True)
    source_id = fields.Str(required=True)


class Event(Schema):
    name = fields.Str()
    short_name = fields.Str()
    event_date = fields.DateTime(required=False, allow_none=True)
    event_closed_date = fields.DateTime(required=False, allow_none=True)
    status = fields.Boolean(default=True)
    game_profile_id = fields.Integer()
    live_stream = fields.Url(required=False, allow_none=True)
    source_competition_id = fields.Integer(required=True)
    source_home_participant_id = fields.Integer(required=True)
    source_away_participant_id = fields.Integer(required=True)
    source = fields.Str(required=True)
    source_id = fields.Str(required=True)
    home_participant = fields.Nested(
        Participant,
        required=False,
        allow_none=True
    )
    away_participant = fields.Nested(
        Participant,
        required=False,
        allow_none=True
    )
    ground_type = fields.Str(required=False, default='Neutral')

class Competition(Schema):
    name = fields.Str()
    short_name = fields.Str(required=False, allow_none=True)
    game_profile_id = fields.Integer(required=False, allow_none=True)
    order_number = fields.Integer(required=False, default=1)
    market_profile = fields.Integer(required=False, allow_none=True)
    status = fields.Boolean(default=True)
    game_type_id = fields.Integer()
    combo_bet = fields.Boolean(default=True)
    start_date = fields.DateTime()
    end_date = fields.DateTime(required=False, allow_none=True)
    live_stream = fields.Url(required=False, allow_none=True)
    source = fields.Str(required=True, allow_none=False)
    source_id = fields.Str(required=True, allow_none=False)
    events = fields.Nested(
        Event,
        required=False,
        allow_none=True,
        many=True
    )


EVENT_SCHEMA_MAP = {
    SOURCE_COMPETITION_CREATED: Competition,
    SOURCE_EVENT_CREATED: Event,
    SOURCE_PARTICIPANT_CREATED: Participant,
}
